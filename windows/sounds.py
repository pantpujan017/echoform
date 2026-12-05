import winsound

def play(kind,enabled=True):
    if not enabled:return
    for hz in {"tick":[650],"capture":[600,880],"start":[880],"end":[540],"error":[320]}.get(kind,[]):
        try:winsound.Beep(hz,80)
        except RuntimeError:pass

