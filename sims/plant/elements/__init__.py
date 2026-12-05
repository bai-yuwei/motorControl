# -*- coding: utf-8 -*-
"""被控对象非理想环节纯函数模块。

每个模块只含无状态的纯函数（环节内部状态如延迟缓冲由 PlantModel 持有），
便于 2.6 按环节独立单测。口径依据 docs/sim/plant_model.md §3。
"""
