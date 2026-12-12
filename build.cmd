@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" || exit /b 1
cl /nologo /std:c++20 /DSYR_VER=2 /DNOMINMAX /Oy- /EHsc /MT /I..\yrref /c test_ownership.cpp test_placement.cpp Clone.cpp


if errorlevel 1 exit /b 1
link /nologo /DLL /OUT:OvercommandClone.dll Clone.obj user32.lib ole32.lib comsuppw.lib

