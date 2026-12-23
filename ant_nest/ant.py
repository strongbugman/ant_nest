import abc
import itertools
import logging
import os
import sys
import time
import typing

import httpx
from httpx import _types
from oxalis.pool import Pool

from . import utils
from .exceptions import Dropped
from .items import Item
from .pipelines import Pipeline
from .reporter import Reporter

pwd = os.getcwd()
if os.path.exists(os.path.join(pwd, "settings.py")):
    sys.path.append(pwd)
    import settings
else:
    from . import _settings_example as settings

__all__ = ["Ant", "CliAnt"]


class Ant(abc.ABC):
    response_pipelines: typing.List[Pipeline] = []
    request_pipelines: typing.List[Pipeline] = []
    item_pipelines: typing.List[Pipeline] = []

    def __init__(self):
        self._start_time = time.time()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.client = httpx.AsyncClient(**settings.HTTPX_CONFIG)
        self.pool = Pool(**settings.POOL_CONFIG)
        self.reporter = Reporter(**settings.REPORTER)

    @property
    def name(self):
        return self.__class__.__name__

    async def request(
        self,
        url: str,
        method: str = "get",
        data: typing.Optional[_types.RequestData] = None,
        files: typing.Optional[_types.RequestFiles] = None,
        json: typing.Any = None,
        params: typing.Optional[_types.QueryParamTypes] = None,
        headers: typing.Optional[_types.HeaderTypes] = None,
        cookies: typing.Optional[_types.CookieTypes] = None,
        # default: use HTTPX_CONFIG["auth"]; None: disable auth for this request
        auth: typing.Union[
            _types.AuthTypes, httpx._client.UseClientDefault, None
        ] = httpx.USE_CLIENT_DEFAULT,
        stream: bool = False,
    ) -> httpx.Response:
        request: httpx.Request = self.client.build_request(
            method,
            url,
            params=params,
            headers=headers,
            cookies=cookies,
            data=data,
            files=files,
            json=json,
        )
        request = await self._pipe(request, self.request_pipelines)
        self.reporter.report(request)

        response = await utils.retry(settings.HTTP_RETRIES, settings.HTTP_RETRY_DELAY)(
            self.client.send
        )(request, auth=auth, stream=stream)

        response = await self._pipe(response, self.response_pipelines)
        self.reporter.report(response)

        return response

    async def collect(self, item: Item):
        self.logger.debug("Collect item: " + str(item))
        await self._pipe(item, self.item_pipelines)
        self.reporter.report(item)

    async def open(self):
        self.logger.info("Opening")
        for pipeline in itertools.chain(
            self.item_pipelines, self.response_pipelines, self.request_pipelines
        ):
            await utils.run_cor_func(pipeline.on_spider_open)

    async def close(self):
        error: typing.Optional[Exception] = None
        try:
            # running tasks can still spawn tasks, so close the pool after all are done
            await self.pool.wait_done()
            await self.pool.wait_close()

            # one broken pipeline must not stop the others from saving their data
            for pipeline in itertools.chain(
                self.item_pipelines, self.response_pipelines, self.request_pipelines
            ):
                try:
                    await utils.run_cor_func(pipeline.on_spider_close)
                except Exception as e:
                    if error is None:
                        error = e
                    else:
                        self.logger.exception("Close pipeline failed")
        finally:
            self.reporter.close()
            await self.client.aclose()

        if error is not None:
            raise error

        self.logger.info("Closed")

    @abc.abstractmethod
    async def run(self):
        """App custom entrance"""

    async def main(self):
        with utils.suppress(self.logger):
            await self.open()
            await self.run()
        with utils.suppress(self.logger):
            await self.close()
        self.logger.info(
            f"Run {self.__class__.__name__:s} in {time.time() - self._start_time:f} seconds"
        )

    async def _pipe(
        self,
        obj: typing.Union[Item, httpx.Request, httpx.Response],
        pipelines: typing.List[Pipeline],
    ) -> typing.Any:
        self.logger.debug("Process obj: " + str(obj))
        raw_obj = obj
        for pipeline in pipelines:
            try:
                obj = await utils.run_cor_func(pipeline.process, obj)
            except Exception as e:
                if isinstance(e, Dropped):
                    self.reporter.report(raw_obj, dropped=True)
                raise e
        return obj


class CliAnt(Ant):
    """As a http client"""

    async def run(self):
        pass
