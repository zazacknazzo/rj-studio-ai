on run
    set product to (POSIX path of (path to library folder from user domain)) & "Application Support/Livia-Agenda-46"
    set logFile to product & "/atalho.log"
    do shell script "umask 077; cd " & quoted form of product & " && (PYTHONPATH=src nohup .venv/bin/python scripts/open_agenda.py >> " & quoted form of logFile & " 2>&1 </dev/null &)"
end run
