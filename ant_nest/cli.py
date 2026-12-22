"""CLI entry points"""

import argparse
import asyncio
import fnmatch
import functools
import inspect
import os
import shutil
import signal
import sys
import typing
from importlib import import_module
from importlib.metadata import version as get_version
from pkgutil import iter_modules

import httpx
import IPython
from IPython.core.async_helpers import get_asyncio_loop

from .ant import Ant, CliAnt

__signal_count = 0


def get_ants(paths: typing.List[str]) -> typing.Dict[str, typing.Type[Ant]]:
    """Get ant classes by package path"""
    modules = []
    results = {}
    # get all modules from packages and subpackages
    for path in paths:
        module: typing.Any = import_module(path)
        modules.append(module)
        if hasattr(module, "__path__"):
            package_path = []
            for _, name, ispkg in iter_modules(module.__path__):
                next_path = path + "." + name
                if ispkg:
                    package_path.append(next_path)
                else:
                    modules.append(import_module(next_path))
            if len(package_path) > 0:
                results.update(get_ants(package_path))
    # get and sift ant class obj from modules
    for module in modules:
        for _, obj in inspect.getmembers(module):
            if isinstance(obj, type) and issubclass(obj, Ant) and obj is not Ant:
                results[module.__name__ + "." + obj.__name__] = obj
    return results


def shutdown_ant(ants: typing.List[Ant]):
    global __signal_count
    ant_names = "+".join([ant.name for ant in ants])

    if __signal_count == 1:
        print(f"Receive shutdown command twice, ant {ant_names:s} shutdown immediately")
        for ant in ants:
            ant.pool.force_close()
        sys.exit()
    __signal_count += 1

    print(f"Graceful shutdown {ant_names:s}...Try again to force shutdown")

    # close coroutine pool
    for ant in ants:
        ant.pool.running = False


async def run_ants(ant_classes: typing.List[typing.Type[Ant]]):
    # ants must be created inside the running loop
    ants = [ant_cls() for ant_cls in ant_classes]
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, functools.partial(shutdown_ant, ants))
    await asyncio.gather(*(ant.main() for ant in ants))


async def request_url(url: str) -> typing.Tuple[CliAnt, httpx.Response]:
    cli_ant = CliAnt()
    return cli_ant, await cli_ant.request(url)


def main(args=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("-a", "--ants", help='ant names, multi name split by "+"')
    parser.add_argument("-l", "--list", help="list ants", action="store_true")
    parser.add_argument(
        "-v", "--version", help="get package version", action="store_true"
    )
    parser.add_argument("-p", "--project", help="project name")
    parser.add_argument("-u", "--url", help="url")
    args = parser.parse_args(args)
    sys.path.append(os.getcwd())

    version = get_version("ant_nest")

    if args.version:
        print(version)
        exit()
    elif args.url:
        # share the loop with IPython, "await cli_ant.request()" works in the shell
        cli_ant, res = get_asyncio_loop().run_until_complete(request_url(args.url))
        objs = {"res": res, "cli_ant": cli_ant}
        IPython.embed(
            header=f"AntNest-{version}\nAvaliable objects:\n"
            + "\n".join([f"{name}\t{objs[name]}" for name in objs]),
            using="asyncio",
        )
        exit()
    elif args.project:
        from . import _settings_example

        try:
            os.mkdir(args.project)
        except FileExistsError as e:  # pragma: no cover
            raise Exception(f"The project {args.project} exists!") from e
        os.mkdir(os.path.join(args.project, "ants"))
        shutil.copyfile(
            _settings_example.__file__, os.path.join(args.project, "settings.py")
        )
        exit()
    # in one project
    try:
        import settings
    except ImportError as e:
        print(e)
        print('Are "settings.py" created?')
        exit(-1)
    try:
        ants = get_ants(settings.ANT_PACKAGES)
    except Exception as e:
        print("There is a problem with finding and loading ants:")
        raise e

    if args.list:
        if len(ants) == 0:
            print("Can`t find any ant from " + ",".join(settings.ANT_PACKAGES))
            exit(-1)
        else:
            print("\n".join(ants.keys()))
    elif args.ants is not None:
        selected_ants: typing.List[typing.Type[Ant]] = []
        for name in args.ants.split("+"):
            temp = fnmatch.filter(ants.keys(), name)
            if len(temp) == 0:
                print(f'Can not find ant by the name "{name:s}"')
                exit(-1)
            else:
                selected_ants.extend([ants[k] for k in temp])

        asyncio.run(run_ants(selected_ants))


if __name__ == "__main__":  # pragma: no cover
    main()
