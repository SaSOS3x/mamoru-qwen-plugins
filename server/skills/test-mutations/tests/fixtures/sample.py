"""Фикстура проверяемого кода: дедупликация с сохранением порядка."""


def unique(items):
    return list(dict.fromkeys(items))