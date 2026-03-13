import csv, requests, sys, os

sys.path.append(os.getcwd())
from pydantic import BaseModel, Field
from typing import Type, Optional
from langchain.tools import BaseTool
from langchain.callbacks.manager import CallbackManagerForToolRun
from langchain.agents import initialize_agent, AgentType

from utils.llm_utils import chatmodel


def find_code(csv_file, dsitrict_name) -> str:
    '''
    根据区域或城市名返回对应的编码
    :param csv_file:
    :param dsitrict:
    :return:
    '''
    # 获取项目根目录路径
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    # 构建csv文件的绝对路径
    csv_path = os.path.join(root_dir, csv_file)

    distirict_map = {}

    with open(csv_path, 'r', encoding='utf-8') as f:
        csv_reader = csv.DictReader(f)
        for row in csv_reader:
            district_code = row['district_geocode'].strip()
            district = row['district'].strip()
            if district not in distirict_map:
                distirict_map[district] = district_code

    return distirict_map.get(dsitrict_name, None)


# 定义WeatherInputArgs类
class WeatherInputArgs(BaseModel):
    location: str = Field(description="要查询天气的位置")


# noinspection PyCompatibility
class WeatherTool(BaseTool):
    name: str = 'weather'
    description: str = '可以查询任意位置的天气'
    args_schema: Type[WeatherInputArgs] = WeatherInputArgs

    def _run(self, location: str, run_manager: Optional[CallbackManagerForToolRun] = None):
        district_code = find_code('langchainlearning/GLM/weather_district_id.csv', "海淀")
        url = "https://api.map.baidu.com/weather/v1/?district_id={}&data_type=now&ak=8P3gVJPWMeg61wbUTrk2SAhDYtJCiVRI".format(
            district_code)

        response = requests.get(url)
        data = response.json()

        # 获取天气基本信息按不同参数中文k-v返回
        text = data['result']['now']['text']
        temp = data['result']['now']['temp']
        rh = data['result']['now']['rh']
        feels_like = data['result']['now']['feels_like']
        wind_class = data['result']['now']['wind_class']
        wind_dir = data['result']['now']['wind_dir']

        return "位置:{}, 当前天气：{} 温度：{}℃ 湿度:{}% 体感温度:{}℃ 风力等级:{} 风向:{}".format(location, text, temp,
                                                                                                rh, feels_like,
                                                                                                wind_class, wind_dir)


tools = [WeatherTool()]

# 使用langchain原生的agent初始化方式
agent = initialize_agent(
    tools=tools,
    llm=chatmodel,
    agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
    verbose=True
)

# 调用agent
resp = agent.invoke({"input": "请查询北京的天气"})
print(resp)
