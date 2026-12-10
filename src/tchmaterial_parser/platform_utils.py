# -*- coding: utf-8 -*-
# Docker 运行时基础设施：统一错误输出。

import sys
import traceback

def print_error(e: Exception) -> None: # 打印错误信息到控制台
    if sys.stderr: # 无控制台运行时 sys.stderr 可能为 None
        traceback.print_exception(e)
