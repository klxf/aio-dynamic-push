import json
import time
from collections import deque

from common import util
from common.logger import log
from common.proxy import my_proxy
from query_task import QueryTask


class QueryMinecraft(QueryTask):
    def __init__(self, config):
        super().__init__(config)
        # 在这里初始化任务需要的参数
        self.cookie = config.get("cookie", "")
        self.category = config.get("category", [])

    def query(self):
        if not self.enable:
            return
        try:
            current_time = time.strftime("%H:%M", time.localtime(time.time()))
            if self.begin_time <= current_time <= self.end_time:
                my_proxy.current_proxy_ip = my_proxy.get_proxy(proxy_check_url="https://www.minecraft.net/content/minecraftnet/language-masters/zh-hans/jcr:content/root/container/image_grid_a_copy_64.articles.page-1.json")
                if self.enable_dynamic_check:
                    self.query_dynamic()
        except Exception as e:
            log.error(f"【Minecraft官网-查询任务-{self.name}】出错：{e}", exc_info=True)

    def query_dynamic(self):
        if self.category is None:
            return
        url = "https://www.minecraft.net/content/minecraftnet/language-masters/zh-hans/jcr:content/root/container/image_grid_a_copy_64.articles.page-1.json"
        response = util.requests_get(url, f"B站-查询首页文章列表-{self.name}")
        if util.check_response_is_ok(response):
            try:
                result = json.loads(str(response.content, "utf-8"))
            except UnicodeDecodeError:
                log.error(f"【Minecraft官网-查询任务-{self.name}】解析数据失败，返回内容：{response.content}")
                return

            if result is None or "article_grid" not in result:
                log.error(f"【Minecraft官网-查询任务-{self.name}】解析数据失败，返回内容：{response.content}")
                return
            else:
                articles = result["article_grid"]
                # 遍历文章列表剔除不需要的分类
                # articles = [article for article in articles if article.get("primary_category", "") in self.category]

                article = articles[0] if len(articles) > 0 else None
                if article is not None:
                    dynamic_title = article["default_tile"]["title"]
                    dynamic_subtitle = article["default_tile"]["sub_header"]
                    dynamic_pic = article["default_tile"]["image"]["imageURL"]
                    dynamic_alt = article["default_tile"]["image"]["alt"]
                    dynamic_url = article["article_url"]
                    dynamic_category = article["primary_category"]

                    # 初始化文章标题列表，用于后续更新检测
                    if self.dynamic_dict.get('minecraft_article_url', None) is None:
                        self.dynamic_dict['minecraft_article_url'] = deque(maxlen=5)
                        for index in range(5):
                            if index < len(articles):
                                self.dynamic_dict['minecraft_article_url'].append(articles[index]["article_url"])
                        log.info(f"【Minecraft官网-查询动态状态-{self.name}】文章列表初始化：{self.dynamic_dict['minecraft_article_url']}")
                        return

                    if dynamic_url not in self.dynamic_dict['minecraft_article_url']:
                        previous_url = self.dynamic_dict['minecraft_article_url'].pop()
                        self.dynamic_dict['minecraft_article_url'].append(previous_url)
                        log.info(f"【Minecraft官网-查询动态状态-{self.name}】上一条文章URL[{previous_url}]，本条文章URL[{dynamic_url}]")
                        self.dynamic_dict['minecraft_article_url'].append(dynamic_url)

                        if dynamic_category not in self.category:
                            log.info(f"【Minecraft官网-查询动态状态-{self.name}】文章分类[{dynamic_category}]不在配置的分类列表中，跳过推送")
                            return

                        title_msg = f"【{dynamic_category}】{dynamic_title}"
                        content = f"{dynamic_subtitle}\n\n{dynamic_alt}"

                        log.info(f"【Minecraft官网-查询动态状态-{self.name}】文章有更新，准备推送：{content[:30]}")
                        self.push_for_minecraft_article(title=title_msg, content=content, pic_url=f"https://www.minecraft.net/{dynamic_pic}", jump_url=f"https://www.minecraft.net/{dynamic_url}", dynamic_raw_data=article)

    def push_for_minecraft_article(self, title=None, content=None, pic_url=None, jump_url=None, dynamic_raw_data=None):
        """
        Minecraft官网文章动态提醒推送
        :param title: 推送标题
        :param content: 推送内容
        :param pic_url: 推送图片地址
        :param jump_url: 推送跳转地址
        :param dynamic_raw_data: 原始数据
        """
        if title is None or content is None or jump_url is None:
            log.error(f"【Minecraft官网-查询动态状态-{self.name}】缺少参数，title:[{title}]，jump_url:[{jump_url}]，content:[{content[:30]}]")
            return
        title = f"【Minecraft官网】{title}"
        super().push(title, content, jump_url, pic_url, extend_data={'dynamic_raw_data': dynamic_raw_data})
