# 计算器

## Description
执行数学计算，支持加减乘除等基本运算。

## Tags
计算, 数学, 计算器

## Parameters
- expression: str [required] - 数学表达式

## Actions
say: 正在计算：{{expression}}
set: result = eval({{expression}})
say: 计算结果：{{result}}

## Examples
2 + 3 * 4
100 / 5 - 3
计算 2 的 10 次方