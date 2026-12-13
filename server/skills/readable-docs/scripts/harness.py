#!/usr/bin/env python3
"""Харнесс навыка readable-docs (класс static).

Доказывает: check_text.py на текстовых фикстурах - чистый текст проходит (exit 0),
канцелярит с тире, стрелками и долей списков выше предела отклоняется (exit 1);
check_layout.py на минимальном docx, собранном zipfile+stdlib (без python-docx и
без lxml), - чистое оформление проходит, нарушения отступов/интервалов/формул
текстом ловятся.

--mutate портит КОПИИ фикстур: тире в чистом тексте и отступ списка в чистом
docx - проверки обязаны поймать. Свои файлы навыка не трогаем.
Коды: 0 проверено, 1 провал, 2 среда не готова.
"""
import io
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
FIX = HERE / "tests" / "fixtures"

fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run(script, *args):
    return subprocess.run([sys.executable, str(HERE / "scripts" / script), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


# ------------------------------------------------------------- сборка docx
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
      '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
      '</Types>')

STYLES = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          f'<w:styles xmlns:w="{W}">'
          '<w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="28"/></w:rPr></w:rPrDefault>'
          '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
          '</w:docDefaults>'
          '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
          '</w:styles>')


def numbering(indent=709, hanging=0, left=0):
    ind = f'<w:ind w:left="{left}" w:firstLine="{indent}"/>' if not hanging else \
          f'<w:ind w:left="{left}" w:hanging="{hanging}"/>'
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:numbering xmlns:w="{W}">'
            f'<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0">'
            f'<w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="-"/>'
            f'<w:pPr>{ind}</w:pPr></w:lvl></w:abstractNum>'
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
            '</w:numbering>')


def p(text="", ppr="", rpr=""):
    if not text and not ppr:
        return "<w:p/>"
    run = f'<w:r>{rpr}<w:t xml:space="preserve">{text}</w:t></w:r>' if text else ''
    return f'<w:p>{ppr}{run}</w:p>'


H1 = '<w:pPr><w:outlineLvl w:val="0"/></w:pPr>'
# Заголовок после первого: красная строка 709 (ГОСТ, правка 2026-12-13).
H1_IND = '<w:pPr><w:outlineLvl w:val="0"/><w:ind w:firstLine="709"/></w:pPr>'
LI = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
TNR = '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/></w:rPr>'
TNR11 = ('<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
         '<w:sz w:val="22"/></w:rPr>')
# Таблица с текстом TNR 11 пт (правило 2026-12-13) и без него (нарушение).
TBL_GOOD = ('<w:tbl><w:tblPr/><w:tr><w:tc><w:tcPr/>'
            f'<w:p><w:r>{TNR11}<w:t>Ячейка</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
TBL_BAD = ('<w:tbl><w:tblPr/><w:tr><w:tc><w:tcPr/>'
           '<w:p><w:r><w:t>Ячейка</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')


def document(defects=False, new_bad=False):
    # new_bad: нарушены только новые правила 2026-12-13 (заголовок после первого без
    # красной строки и TNR, таблица без TNR 11 пт), старые правила соблюдены.
    bad_new = defects or new_bad
    body = [
        p("Министерство науки и высшего образования"),
        p("Кафедра информатики"),
        p("ОТЧЕТ"),
        p("Тема: проверка оформления"),
        p("Выполнил: студент"),
        p("Город 2026"),
        p("1 Основная часть", H1, TNR),
        p("Текст основной части. Он написан простыми предложениями.",
          '<w:pPr><w:spacing w:after="200"/></w:pPr>' if defects else ""),
    ]
    if not defects:
        body.append(p())  # пустая строка перед подписью таблицы
    body += [
        p("Таблица 1 - Пример таблицы"),
        TBL_BAD if bad_new else TBL_GOOD,
        p(),
        p("первый пункт списка", LI),
        p("второй пункт списка", LI),
        p(),
        p("2 Вторая часть", H1 if bad_new else H1_IND, '' if bad_new else TNR),
        p("Заключение."),
    ]
    if defects:
        body.append(p("R(6) = 37"))  # формула текстом
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:document xmlns:w="{W}"><w:body>{"".join(body)}</w:body></w:document>')


def build_docx(path, defects=False, new_bad=False):
    num = numbering(indent=400 if defects else 709,
                    hanging=360 if defects else 0, left=720 if defects else 0)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("word/document.xml", document(defects, new_bad))
        z.writestr("word/styles.xml", STYLES)
        z.writestr("word/numbering.xml", num)


def corrupt_docx(src, dst):
    """Точечная порча копии: отступ списка 709->400, красная строка заголовка 709->0,
    кегль таблицы 22->28. Проверки обязаны поймать и старое, и новое правило."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.namelist():
            data = zin.read(item)
            if item == "word/numbering.xml":
                data = data.replace(b'w:firstLine="709"', b'w:firstLine="400"')
            if item == "word/document.xml":
                data = data.replace(b'<w:ind w:firstLine="709"/>', b'<w:ind w:firstLine="0"/>')
                data = data.replace(b'<w:sz w:val="22"/>', b'<w:sz w:val="28"/>')
            zout.writestr(item, data)


def main():
    for f in ("check_text.py", "check_layout.py"):
        if not (HERE / "scripts" / f).is_file():
            print(f"среда не готова: нет scripts/{f}")
            return 2
    for f in ("text_clean.md", "text_bureaucratic.md"):
        if not (FIX / f).is_file():
            print(f"среда не готова: нет фикстуры {f}")
            return 2

    with tempfile.TemporaryDirectory(prefix="rd-harness-") as td:
        tmp = Path(td)
        clean_md = tmp / "text_clean.md"
        clean_md.write_text((FIX / "text_clean.md").read_text(encoding="utf-8"), encoding="utf-8")
        clean_docx = tmp / "clean.docx"
        build_docx(clean_docx)
        dirty_docx = tmp / "dirty.docx"
        build_docx(dirty_docx, defects=True)
        new_bad_docx = tmp / "new_bad.docx"
        build_docx(new_bad_docx, new_bad=True)

        if MUTATE:
            # Порча 1: тире в копии чистого текста.
            t = clean_md.read_text(encoding="utf-8")
            clean_md.write_text(t.replace("Поэтому база получает меньше запросов",
                                          "Поэтому база получает меньше запросов — и это важно"),
                                encoding="utf-8")
            # Порча 2: отступ списка в копии чистого docx.
            corrupted = tmp / "corrupted.docx"
            corrupt_docx(clean_docx, corrupted)
            clean_docx = corrupted

        # 1. check_text: чистый текст проходит.
        r = run("check_text.py", str(clean_md))
        check("text-clean-passes", r.returncode == 0 and "жёсткие правила соблюдены" in r.stdout)

        # 2. check_text: канцелярит отклоняется (тире, стрелки, доля списков, обороты).
        r = run("check_text.py", str(FIX / "text_bureaucratic.md"))
        dashes = re.search(r"Длинные тире и их замены: (\d+)", r.stdout)
        arrows = re.search(r"Стрелки \(знаки и запись «->»\): (\d+)", r.stdout)
        heavy = re.search(r"Тяжёлые обороты: (\d+)", r.stdout)
        check("text-bureaucratic-rejected",
              r.returncode == 1 and bool(dashes) and int(dashes.group(1)) >= 1
              and bool(arrows) and int(arrows.group(1)) >= 1
              and "ПРЕВЫШЕНИЕ" in r.stdout
              and bool(heavy) and int(heavy.group(1)) >= 3)

        # 3. check_layout: чистый минимальный docx проходит.
        r = run("check_layout.py", str(clean_docx))
        check("layout-clean-passes", r.returncode == 0 and "Нарушений оформления нет" in r.stdout)

        # 4. check_layout: нарушения ловятся (отступ списка, интервалы, формула текстом).
        r = run("check_layout.py", str(dirty_docx))
        check("layout-dirty-rejected",
              r.returncode == 1 and "Нарушений:" in r.stdout
              and "пункт списка" in r.stdout
              and "интервал перед или после абзаца не 0" in r.stdout
              and "формула или обозначение набраны текстом" in r.stdout)

        # 4b. Новые правила 2026-12-13: заголовок после первого (красная строка + TNR)
        # и таблица (TNR 11 пт). Фикстура нарушает только их - проверка обязана поймать.
        r = run("check_layout.py", str(new_bad_docx))
        check("layout-new-rules-rejected",
              r.returncode == 1 and "заголовок после первого: нет красной строки" in r.stdout
              and "заголовок после первого: шрифт" in r.stdout
              and "таблица: шрифт" in r.stdout
              and "таблица: кегль" in r.stdout)

    # 5. Структура навыка: фронтматтер, описание <= 500, формат Harness, скрипты на месте.
    skill = (HERE / "SKILL.md").read_text(encoding="utf-8")
    desc = re.search(r'description: "(.*?)"\n', skill, re.S)
    harness_sec = re.search(r"^## Harness\n(.*?)\Z", skill, re.M | re.S)
    need = ["Доказывает:", "Запуск:", "Ожидание:", "Класс: static", "Мутация:", "Не покрывает:"]
    scripts_ok = all((HERE / "scripts" / f).is_file() for f in
                     ("check_text.py", "check_layout.py", "fix_proofing.py", "omml.py", "terms_ru_it.txt"))
    check("skill-structure",
          "name: readable-docs" in skill
          and bool(desc) and len(desc.group(1)) <= 500
          and bool(harness_sec) and all(s in harness_sec.group(1) for s in need)
          and "TODO" not in skill and scripts_ok)

    if MUTATE and not fails:
        check("mutation-not-red", False)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())