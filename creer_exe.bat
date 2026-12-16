@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Ferme ChercheurPseudos.exe s'il est ouvert, puis appuie sur une touche.
pause >nul
taskkill /im ChercheurPseudos.exe /f >nul 2>&1
echo.
echo Installation des modules necessaires...
py -m pip install --upgrade pyautogui pyperclip pillow pynput numpy pyinstaller
if errorlevel 1 (
    echo.
    echo Python est introuvable. Installe-le depuis python.org
    echo en cochant bien "Add python.exe to PATH", puis relance ce fichier.
    pause
    exit /b
)
echo.
echo Creation de l'exe...
py -m PyInstaller --noconfirm --onefile --console --name ChercheurPseudos chercheur_pseudos.py
if exist dist\ChercheurPseudos.exe (
    echo.
    echo Fini ! Lance dist\ChercheurPseudos.exe
    echo Tes listes et ton webhook.txt dans dist\ sont gardes.
) else (
    echo.
    echo La creation a echoue, regarde les messages au-dessus.
)
pause
