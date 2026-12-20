-- This app lives in outputs beside work/repo. It embeds no password.
on run
    set bundlePath to POSIX path of (path to me)
    set base to do shell script "cd " & quoted form of bundlePath & " && cd ../../work/repo && pwd -P"
    set launcherCommand to quoted form of (base & "/scripts/livia.command")
    set privateDir to base & "/.local/pilot/"
    set chosen to choose from list {"Abrir a Lívia", "Ver acesso inicial", "Abrir caixa de recuperação", "Encerrar a Lívia"} with title "Lívia no Mac" with prompt "Ambiente local para testes com dados fictícios" default items {"Abrir a Lívia"} OK button name "Continuar" cancel button name "Cancelar"
    if chosen is false then return
    set taskName to item 1 of chosen
    if taskName is "Encerrar a Lívia" then
        do shell script (launcherCommand & " parar")
        return
    end if
    do shell script (launcherCommand & " iniciar")
    if taskName is "Abrir a Lívia" then
        open location "http://127.0.0.1:4185/"
    else if taskName is "Ver acesso inicial" then
        set initial to privateDir & "admin.txt"
        try
            do shell script "test -f " & quoted form of initial
            do shell script "/usr/bin/open -a TextEdit " & quoted form of initial
        on error
            display dialog "A senha inicial já foi redefinida. Use Esqueci minha senha na tela de entrada." buttons {"OK"} default button 1
        end try
    else
        do shell script "/usr/bin/open " & quoted form of (privateDir & "mail")
    end if
end run
