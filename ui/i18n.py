import streamlit as st

from ui import text_catalog


def is_english() -> bool:
    return st.session_state.get("language") == "English"


def tr(chinese, english):
    return english if is_english() else chinese


def translate_text(text):
    return text_catalog.localize_text(text, is_english())


def translate_texts(items):
    return tuple(translate_text(item) for item in items)


def translate_error(error):
    if isinstance(error, FileNotFoundError):
        return tr("方案文件不存在或已被删除。", "The project file does not exist or has been deleted.")
    if isinstance(error, PermissionError):
        return tr("没有项目目录的访问权限。", "No permission to access the project directory.")
    if isinstance(error, OSError):
        return tr(
            "文件系统操作失败，请检查项目目录权限和磁盘空间。",
            "The file system operation failed; check the project directory permissions and disk space.",
        )
    return text_catalog.localize_error(str(error), is_english())


def join_texts(items):
    return tr("；", "; ").join(translate_text(item) for item in items)


def study_column_label(column):
    return text_catalog.study_column_label(column, is_english())


def translate_study_rows(rows):
    return [
        {
            study_column_label(column): (
                translate_error(value)
                if column == "error" and isinstance(value, str)
                else translate_text(value)
                if column == "classification" and isinstance(value, str)
                else value
            )
            for column, value in row.items()
        }
        for row in rows
    ]
