#!/usr/bin/env python3
"""Фикстурный чекер: названная проверка unique-dedup ловит обещанное -
unique([1,1,2,3,3]) == [1,2,3]. Печатает число сравнений (>0). Коды: 0 зелёный, 1 красный."""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("sample", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

comparisons = 0
result = mod.unique([1, 1, 2, 3, 3])
comparisons += 1
ok = result == [1, 2, 3]
print(f"unique-dedup: {'ok' if ok else 'FAIL'} (comparisons: {comparisons}, result: {result})")
sys.exit(0 if ok and comparisons > 0 else 1)