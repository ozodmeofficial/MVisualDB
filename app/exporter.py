"""Loyihadan mustaqil dastur (EXE) va o'rnatuvchi skriptini yaratish."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys

from .database import Database
from .model import Project
from .widgets import resolve_path

RUNTIME_MARKER = "runtime.json"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def find_iscc() -> str | None:
    cands = [
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Inno Setup 6", "ISCC.exe"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Inno Setup 6", "ISCC.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return shutil.which("iscc") or shutil.which("ISCC")


def export_app(project: Project, target_dir: str, app_name: str, include_data: bool = True,
               make_iss: bool = True, icon: str = "", compile_installer: bool = True) -> dict:
    """Natija: {'dir': papka, 'exe': exe yo'li yoki None, 'iss': skript, 'setup': installer yoki None}"""
    out = os.path.join(target_dir, app_name)
    os.makedirs(out, exist_ok=True)
    p2 = project.clone()

    # Rasmlarni nusxalash
    img_dir = os.path.join(out, "images")
    for form in p2.forms:
        for c in form.components:
            img = c.props.get("image")
            if c.type == "Image" and img:
                src = resolve_path(project, img)
                if os.path.isfile(src):
                    os.makedirs(img_dir, exist_ok=True)
                    shutil.copy2(src, os.path.join(img_dir, os.path.basename(src)))
                    c.props["image"] = "images/" + os.path.basename(src)

    p2.db_file = "data.sqlite"
    p2.save(os.path.join(out, "app.mvdproj"))

    # Baza
    db_out = os.path.join(out, "data.sqlite")
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(db_out + suffix):
            os.remove(db_out + suffix)
    src_db = project.db_path()
    if include_data and os.path.exists(src_db):
        src = sqlite3.connect(src_db)
        dst = sqlite3.connect(db_out)
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
        dst.close()
        src.close()
    db = Database(db_out)
    db.sync(p2)
    db.conn.execute("PRAGMA journal_mode=DELETE")
    db.close()

    with open(os.path.join(out, RUNTIME_MARKER), "w", encoding="utf-8") as fh:
        json.dump({"project": "app.mvdproj", "db": "data.sqlite", "app_name": app_name,
                   "title": project.name, "version": project.version}, fh, ensure_ascii=False, indent=2)

    icon_dst = ""
    if icon and os.path.isfile(icon):
        icon_dst = os.path.join(out, "app.ico")
        shutil.copy2(icon, icon_dst)

    exe = None
    if is_frozen():
        exe = os.path.join(out, app_name + ".exe")
        shutil.copy2(sys.executable, exe)
    else:
        main_py = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
        with open(os.path.join(out, "run.bat"), "w", encoding="utf-8") as fh:
            fh.write(f'@echo off\r\ncd /d "%~dp0"\r\npython "{main_py}" --run "%~dp0app.mvdproj"\r\n')
        with open(os.path.join(out, "run.sh"), "w", encoding="utf-8") as fh:
            fh.write(f'#!/bin/sh\ncd "$(dirname "$0")"\npython3 "{main_py}" --run "$(pwd)/app.mvdproj"\n')

    result = {"dir": out, "exe": exe, "iss": None, "setup": None}
    if make_iss:
        iss = os.path.join(out, "setup.iss")
        with open(iss, "w", encoding="utf-8-sig") as fh:
            fh.write(make_iss_text(app_name, project.name, project.version, project.author, bool(icon_dst)))
        result["iss"] = iss
        if compile_installer and exe and sys.platform == "win32":
            iscc = find_iscc()
            if iscc:
                r = subprocess.run([iscc, "/Q", iss], cwd=out, capture_output=True,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                setup = os.path.join(out, "installer", f"{app_name}-Setup.exe")
                if r.returncode == 0 and os.path.exists(setup):
                    result["setup"] = setup
    return result


def make_iss_text(app_name: str, title: str, version: str, author: str, has_icon: bool) -> str:
    title = title.replace('"', "'")
    icon_line = "SetupIconFile=app.ico\n" if has_icon else ""
    icon_param = ' IconFilename: "{app}\\app.ico";' if has_icon else ""
    return f"""; {title} uchun o'rnatuvchi (Inno Setup 6). QVisualDB tomonidan yaratildi.
[Setup]
AppId={{{{QVDB-{app_name}}}
AppName={title}
AppVersion={version}
AppPublisher={author or title}
DefaultDirName={{autopf}}\\{app_name}
DefaultGroupName={title}
OutputDir=installer
OutputBaseFilename={app_name}-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
UninstallDisplayIcon={{app}}\\{app_name}.exe
{icon_line}
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{{cm:CreateDesktopIcon}}"; GroupDescription: "{{cm:AdditionalIcons}}"

[Files]
Source: "{app_name}.exe"; DestDir: "{{app}}"; Flags: ignoreversion
Source: "app.mvdproj"; DestDir: "{{app}}"; Flags: ignoreversion
Source: "runtime.json"; DestDir: "{{app}}"; Flags: ignoreversion
Source: "data.sqlite"; DestDir: "{{app}}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "images\\*"; DestDir: "{{app}}\\images"; Flags: ignoreversion recursesubdirs skipifsourcedoesntexist
{'Source: "app.ico"; DestDir: "{app}"; Flags: ignoreversion' if has_icon else ''}

[Icons]
Name: "{{group}}\\{title}"; Filename: "{{app}}\\{app_name}.exe";{icon_param}
Name: "{{group}}\\{{cm:UninstallProgram,{title}}}"; Filename: "{{uninstallexe}}"
Name: "{{autodesktop}}\\{title}"; Filename: "{{app}}\\{app_name}.exe"; Tasks: desktopicon;{icon_param}

[Run]
Filename: "{{app}}\\{app_name}.exe"; Description: "{{cm:LaunchProgram,{title}}}"; Flags: nowait postinstall skipifsilent
"""
