# 天气查询

## Description
查询指定城市的天气信息，提供温度、天气状况等详细数据。

## Tags
天气, 查询, 温度

## Parameters
- city: str [required] - 要查询的城市名称
- date: str [optional] - 查询日期，默认今天

## Actions
say: 正在查询{{city}}的天气信息...
call: weather_api city={{city}} date={{date}}
say: 查询结果：{{weather_result}}

## Examples
查询北京今天的天气
帮我看看上海的天气如何