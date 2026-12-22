from bs4 import BeautifulSoup
from lxml import html

from ant_nest.ant import Ant
from ant_nest.pipelines import ItemFieldReplacePipeline


class GithubAnt(Ant):
    """Crawl trending repositories from github"""

    item_pipelines = [
        ItemFieldReplacePipeline(
            ("meta_content",), excess_chars=("\r", "\n", "\t", "  ")
        )
    ]

    async def crawl_repo(self, url):
        """Crawl information from one repo"""
        response = await self.request(url)
        # extract item from response
        item = dict()
        element = html.fromstring(response.text)
        # "author/title"
        full_name = element.xpath(
            '//meta[@name="octolytics-dimension-repository_nwo"]/@content'
        )[0]
        item["author"], item["title"] = full_name.split("/")
        item["meta_content"] = element.xpath(
            '//meta[@property="og:description"]/@content'
        )[0]
        item["origin_url"] = str(response.url)

        await self.collect(item)  # let item go through pipelines(be cleaned)
        self.logger.info("*" * 70 + "I got one hot repo!\n" + str(item))

    async def run(self):
        """App entrance, our play ground"""
        response = await self.request("https://github.com/explore")
        soup = BeautifulSoup(response.text, "html.parser")
        urls = set()
        for node in soup.select("article h3 a.text-bold"):
            urls.add(response.url.join(node["href"]))
        for url in urls:
            # crawl many repos with our coroutines pool
            self.pool.spawn(self.crawl_repo(url))
        self.logger.info("Waiting...")
