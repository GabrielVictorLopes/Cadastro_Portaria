@echo off
setlocal
cd /d "%~dp0"

set "PY=py"
where py >nul 2>nul || set "PY=python"
%PY% --version || goto :erro

echo.
echo [1/3] Instalando o PyInstaller...
%PY% -m pip install --upgrade pyinstaller || goto :erro

echo.
echo [2/3] Rodando os testes...
%PY% -m unittest discover -s testes -t . || goto :erro

echo.
echo [3/3] Gerando o executavel...
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name CadastroPortaria --icon icone.ico --add-data "interface/imagens;interface/imagens" index.py || goto :erro

echo.
echo Pronto: dist\CadastroPortaria.exe
pause
exit /b 0

:erro
echo.
echo Falhou. Veja a mensagem de erro acima.
pause
exit /b 1
