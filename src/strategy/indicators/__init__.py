"""
技术指标模块

包含各类技术分析指标:
- WR: 威廉指标 (Williams %R)
- CCI: 商品通道指数 (Commodity Channel Index)
- WR_CCI_Combo: WR/CCI组合指标
"""

from .wr_cci import (
    # 枚举类型
    WRSignal,
    CCISignal,
    # 结果数据类
    WRResult,
    CCIResult,
    # 指标类
    WilliamsR,
    CommodityChannelIndex,
    WR_CCI_Combo,
    # 便捷函数
    calculate_wr,
    calculate_cci,
    add_wr_cci_to_df,
)

__all__ = [
    # WR相关
    "WRSignal",
    "WRResult",
    "WilliamsR",
    "calculate_wr",
    # CCI相关
    "CCISignal",
    "CCIResult",
    "CommodityChannelIndex",
    "calculate_cci",
    # 组合
    "WR_CCI_Combo",
    "add_wr_cci_to_df",
]
