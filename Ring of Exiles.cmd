@echo off
title Ring of Exiles
python --version >nul 2>&1 || (echo Python 3 is needed: https://www.python.org/downloads/ & pause & exit /b 1)
start "" pythonw "%~dp0server.py" %*
