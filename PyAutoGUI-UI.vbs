' Lancador silencioso do PyAutoGUI-UI para Windows (abre sem piscar janela de terminal)
Option Explicit

Dim shell, fso, appDir, mainScript, batScript
Dim pythonwExe, args, i, arg, checkOnly

Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

appDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainScript = fso.BuildPath(appDir, "main.py")
batScript = fso.BuildPath(appDir, "PyAutoGUI-UI.bat")

args = ""
checkOnly = False
For i = 0 To WScript.Arguments.Count - 1
    arg = WScript.Arguments(i)
    If LCase(arg) = "--check-only" Then
        checkOnly = True
    Else
        args = args & " """ & Replace(arg, """", """""") & """"
    End If
Next

Function TestPython(pyPath)
    Dim cmd, rc
    TestPython = False
    If Not fso.FileExists(pyPath) Then Exit Function
    cmd = """" & pyPath & """ -c ""import sys, tkinter, pyautogui, openpyxl; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"""
    On Error Resume Next
    rc = shell.Run(cmd, 0, True)
    If Err.Number = 0 And rc = 0 Then TestPython = True
    Err.Clear
    On Error GoTo 0
End Function

Function FindWorkingPythonW()
    Dim folder, subFolder, localAppData, pyExe, pywExe
    FindWorkingPythonW = ""

    ' 1. Virtualenvs locais
    Dim venvCandidates(1)
    venvCandidates(0) = fso.BuildPath(appDir, ".venv\Scripts")
    venvCandidates(1) = fso.BuildPath(appDir, "venv\Scripts")
    For Each folder In venvCandidates
        pyExe = fso.BuildPath(folder, "python.exe")
        pywExe = fso.BuildPath(folder, "pythonw.exe")
        If TestPython(pyExe) And fso.FileExists(pywExe) Then
            FindWorkingPythonW = pywExe
            Exit Function
        End If
    Next

    ' 2. Python Install Manager (%LOCALAPPDATA%\Python\pythoncore-*)
    localAppData = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
    Dim pyCoreRoot
    pyCoreRoot = fso.BuildPath(localAppData, "Python")
    If fso.FolderExists(pyCoreRoot) Then
        For Each subFolder In fso.GetFolder(pyCoreRoot).SubFolders
            If LCase(Left(subFolder.Name, 10)) = "pythoncore" Then
                pyExe = fso.BuildPath(subFolder.Path, "python.exe")
                pywExe = fso.BuildPath(subFolder.Path, "pythonw.exe")
                If TestPython(pyExe) And fso.FileExists(pywExe) Then
                    FindWorkingPythonW = pywExe
                    Exit Function
                End If
            End If
        Next
    End If

    ' 3. Instalacoes padrao (%LOCALAPPDATA%\Programs\Python\Python3*)
    Dim progPyRoot
    progPyRoot = fso.BuildPath(localAppData, "Programs\Python")
    If fso.FolderExists(progPyRoot) Then
        For Each subFolder In fso.GetFolder(progPyRoot).SubFolders
            pyExe = fso.BuildPath(subFolder.Path, "python.exe")
            pywExe = fso.BuildPath(subFolder.Path, "pythonw.exe")
            If TestPython(pyExe) And fso.FileExists(pywExe) Then
                FindWorkingPythonW = pywExe
                Exit Function
            End If
        Next
    End If
End Function

shell.CurrentDirectory = appDir
pythonwExe = FindWorkingPythonW()

If checkOnly Then
    If pythonwExe <> "" Then
        WScript.Echo "[OK] PythonW: " & pythonwExe
        WScript.Quit 0
    Else
        WScript.Echo "[WARN] Fallback para PyAutoGUI-UI.bat"
        WScript.Quit 1
    End If
End If

If pythonwExe <> "" Then
    shell.Run """" & pythonwExe & """ """ & mainScript & """" & args, 0, False
Else
    ' Fallback visivel para o .bat (instala dependencias ou exibe erro claro)
    shell.Run "cmd /c """"" & batScript & """" & args & """", 1, False
End If
