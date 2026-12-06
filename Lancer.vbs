' Lance Sans Veille sans fenêtre de console.
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = scriptDir

pythonw = "pythonw.exe"
On Error Resume Next
names = Array("pythonw.exe", "pyw.exe")
For Each n In names
    probe = shell.Exec("where " & n)
    If Not probe.StdOut.AtEndOfStream Then pythonw = n
Next
On Error GoTo 0

shell.Run """" & pythonw & """ """ & scriptDir & "\app.py""", 0, False
