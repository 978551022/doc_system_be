"""
联网搜索模块
支持多种搜索引擎的实时网络搜索
支持Tavily、DuckDuckGo等搜索引擎
"""

import asyncio
import aiohttp
from typing import List, Dict, Optional
from datetime import datetime
import logging
import os

logger = logging.getLogger("app")


class OnlineSearchResult:
    """搜索结果数据类"""

    def __init__(self, title: str, url: str, snippet: str, source: str = "online", score: float = 0.0):
        self.title = title
        self.url = url
        self.snippet = snippet
        self.source = source
        self.timestamp = datetime.now()
        self.score = score

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "score": self.score
        }


class OnlineSearcher:
    """联网搜索器"""

    def __init__(self, timeout: int = 10, max_results: int = 5):
        """
        初始化联网搜索器

        Args:
            timeout: 请求超时时间（秒）
            max_results: 最大返回结果数
        """
        self.timeout = timeout
        self.max_results = max_results
        self.session: Optional[aiohttp.ClientSession] = None
        self.tavily_api_key = os.environ.get('TAVILY_API_KEY', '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')

    async def __aenter__(self):
        """异步上下文管理器入口"""
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout))
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        if self.session:
            await self.session.close()

    async def search_tavily(self, query: str) -> List[OnlineSearchResult]:
        """
        使用Tavily API进行搜索（专为AI应用设计的搜索API）

        Args:
            query: 搜索查询

        Returns:
            List[OnlineSearchResult]: 搜索结果列表
        """
        try:
            if not self.tavily_api_key:
                logger.warning("TAVILY_API_KEY未设置，切换到DuckDuckGo")
                return await self.search_duckduckgo(query)

            if not self.session:
                self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout))

            # Tavily Search API
            url = "https://api.tavily.com/search"
            payload = {
                "api_key": self.tavily_api_key,
                "query": query,
                "search_depth": "basic",
                "max_results": self.max_results,
                "include_answer": True,
                "include_raw_content": False,
                "include_images": False,
            }

            async with self.session.post(url, json=payload) as response:
                if response.status != 200:
                    logger.warning(f"Tavily搜索失败: HTTP {response.status}")
                    return []

                data = await response.json()

                results = []

                # 处理Tavily的answer（AI生成的摘要）
                if data.get("answer"):
                    results.append(OnlineSearchResult(
                        title=f"AI摘要: {query}",
                        url="",
                        snippet=data.get("answer", ""),
                        source="tavily_answer",
                        score=1.0
                    ))

                # 处理搜索结果
                for item in data.get("results", []):
                    results.append(OnlineSearchResult(
                        title=item.get("title", ""),
                        url=item.get("url", ""),
                        snippet=item.get("content", ""),
                        source="tavily",
                        score=item.get("score", 0.0)
                    ))

                logger.info(f"Tavily搜索完成，返回 {len(results)} 条结果")
                return results[:self.max_results]

        except asyncio.TimeoutError:
            logger.error(f"Tavily搜索超时: {query}")
            return []
        except Exception as e:
            logger.error(f"Tavily搜索失败: {str(e)}")
            return []

    async def search_duckduckgo(self, query: str) -> List[OnlineSearchResult]:
        """
        使用DuckDuckGo进行搜索（备用，无需API key）

        Args:
            query: 搜索查询

        Returns:
            List[OnlineSearchResult]: 搜索结果列表
        """
        try:
            if not self.session:
                self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout))

            # DuckDuckGo Instant Answer API
            url = "https://api.duckduckgo.com/"
            params = {
                "q": query,
                "format": "json"
            }

            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    logger.warning(f"DuckDuckGo搜索失败: HTTP {response.status}")
                    return []

                data = await response.json()

                results = []

                # 处理Abstract（即时摘要）
                if data.get("Abstract"):
                    results.append(OnlineSearchResult(
                        title=data.get("Heading", query),
                        url=data.get("AbstractURL", ""),
                        snippet=data.get("Abstract", ""),
                        source="duckduckgo_abstract"
                    ))

                # 处理RelatedTopics（相关主题）
                related_topics = data.get("RelatedTopics", [])
                for topic in related_topics[:self.max_results]:
                    if isinstance(topic, dict) and topic.get("Text") and topic.get("FirstURL"):
                        results.append(OnlineSearchResult(
                            title=topic.get("Text", "").split(" - ")[0][:100],
                            url=topic.get("FirstURL", ""),
                            snippet=topic.get("Text", ""),
                            source="duckduckgo_related"
                        ))

                logger.info(f"DuckDuckGo搜索完成，返回 {len(results)} 条结果")
                return results[:self.max_results]

        except asyncio.TimeoutError:
            logger.error(f"DuckDuckGo搜索超时: {query}")
            return []
        except Exception as e:
            logger.error(f"DuckDuckGo搜索失败: {str(e)}")
            return []

    async def search(self, query: str, engine: str = "auto") -> List[OnlineSearchResult]:
        """
        执行联网搜索

        Args:
            query: 搜索查询
            engine: 搜索引擎（auto、tavily、duckduckgo）

        Returns:
            List[OnlineSearchResult]: 搜索结果列表
        """
        if engine == "auto":
            # 优先使用Tavily，如果失败则使用DuckDuckGo
            if self.tavily_api_key:
                results = await self.search_tavily(query)
                if results:
                    return results
            return await self.search_duckduckgo(query)
        elif engine == "tavily":
            return await self.search_tavily(query)
        elif engine == "duckduckgo":
            return await self.search_duckduckgo(query)
        else:
            logger.warning(f"不支持的搜索引擎: {engine}，使用默认引擎")
            return await self.search(engine="auto", query=query)

    async def search_with_retry(self, query: str, max_retries: int = 2) -> List[OnlineSearchResult]:
        """
        带重试的搜索

        Args:
            query: 搜索查询
            max_retries: 最大重试次数

        Returns:
            List[OnlineSearchResult]: 搜索结果列表
        """
        for attempt in range(max_retries + 1):
            try:
                results = await self.search(query)
                if results:
                    return results
                elif attempt < max_retries:
                    logger.warning(f"搜索未返回结果，重试 {attempt + 1}/{max_retries}")
                    await asyncio.sleep(0.5 * (attempt + 1))
            except Exception as e:
                logger.error(f"搜索尝试 {attempt + 1} 失败: {str(e)}")
                if attempt < max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))

        return []


# 使用示例
async def online_search_example():
    """联网搜索示例"""
    async with OnlineSearcher() as searcher:
        results = await searcher.search_with_retry("FastAPI Python framework")

        for i, result in enumerate(results, 1):
            print(f"\n结果 {i}:")
            print(f"  标题: {result.title}")
            print(f"  URL: {result.url}")
            print(f"  摘要: {result.snippet[:100]}...")


if __name__ == "__main__":
    import asyncio
    asyncio.run(online_search_example())
