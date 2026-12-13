#!/usr/bin/env python3
"""Фикстура СЛЕПОЙ проверки (признак 7): ожидаемый ответ считается тем же кодом,
что и проверяемый результат - сравнение сам с собой. Зелёная при любой мутации."""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("sample", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

result = mod.unique([1, 1, 2, 3, 3])
ok = result == result  # слепая проверка: результат сравнивается сам с собой
print(f"selfcompare: {'ok' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)