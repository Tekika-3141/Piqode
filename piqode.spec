# PyInstaller定義(GUIとCLIを1つのフォルダに)
opts = dict(hiddenimports=["pi_heif", "PySide6.QtSvg"], excludes=["pytest", "segno", "rawpy", "tkinter"])
gui = Analysis(["gui.py"], **opts)
cli = Analysis(["cli.py"], **opts)
exes = [EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=name, console=console, icon="assets/piqode.ico")
        for a, name, console in ((gui, "Piqode", False), (cli, "piqode-cli", True))]
COLLECT(*exes, gui.binaries, gui.datas, cli.binaries, cli.datas, [("assets/piqode.ico", "assets/piqode.ico", "DATA")], name="Piqode")
