"""Cancelable file-reading jobs; Tk operations stay on the UI thread."""
import queue
import threading
import tkinter as tk


class BackgroundTask:
    def __init__(self,owner):
        self.owner=owner;self.job=None;self.stop=None
        owner.bind('<Destroy>',self._destroy,add='+')

    def _destroy(self,event):
        if event.widget==self.owner:self.cancel()

    def cancel(self):
        if self.stop is not None:self.stop.set()
        if self.job is not None:
            try:self.owner.after_cancel(self.job)
            except tk.TclError:pass
        self.job=None

    def start(self,function,on_done,on_error):
        self.cancel();stop=threading.Event();self.stop=stop;result=queue.Queue(maxsize=1)
        def work():
            try:result.put((True,function(stop)))
            except Exception as error:result.put((False,error))
        def poll():
            self.job=None
            if stop.is_set():return
            try:ok,value=result.get_nowait()
            except queue.Empty:
                self.job=self.owner.after(40,poll);return
            (on_done if ok else on_error)(value)
        threading.Thread(target=work,daemon=True,name='PyMenu directory reader').start()
        self.job=self.owner.after(40,poll)
