Изменённые файлы: src/config.py, tests/test_config.py
Проверки:
python -m pytest tests/test_config.py - 7 из 9 прошли, лог tests/pytest.log
python scripts/check_step.py 3 - exit 0, вывод в step3.log
Не сделано: многострочные значения (задача T3a, два способа путают отступы)
Ошибки по ходу: регулярка путала отступы; причина - жадный захват; обошёл якорем строки; предотвратит тест на "[a.b]"
Расхождения с решениями: нет