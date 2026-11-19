import os, shutil, subprocess, tempfile, tkinter as tk
from collections import deque
from tkinter import filedialog, messagebox, ttk
try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    BaseTk, DRAG_DROP_AVAILABLE = TkinterDnD.Tk, True
except ImportError:
    BaseTk, DRAG_DROP_AVAILABLE = tk.Tk, False

APP_TITLE='Go!GrabFrame'
VIDEO_EXTENSIONS={'.mp4','.mov','.mkv','.avi','.webm','.m4v'}
THEMES={
'light': {'bg':'#f7f3ea','panel':'#fffaf2','text':'#252733','muted':'#6a6b78','cyan':'#65c7cf','pink':'#e9a2bd','mint':'#8bc9ad','lav':'#aaa0d9','yellow':'#ddc768','input':'#fffdf8','select':'#dff1ef'},
'dark': {'bg':'#171a20','panel':'#1e222b','text':'#ece9df','muted':'#9da5b3','cyan':'#65c7cf','pink':'#e9a2bd','mint':'#8bc9ad','lav':'#aaa0d9','yellow':'#ddc768','input':'#13161c','select':'#2a3a3e'} }

def find_ffmpeg():
    p=shutil.which('ffmpeg')
    if p:return p
    p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'ffmpeg.exe')
    return p if os.path.exists(p) else None

def spopts():
    if os.name!='nt': return {}
    si=subprocess.STARTUPINFO(); si.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    return {'creationflags':subprocess.CREATE_NO_WINDOW,'startupinfo':si}

def run_ffmpeg(args):
    exe=find_ffmpeg()
    if not exe: raise RuntimeError('FFmpeg was not found. Install FFmpeg or place ffmpeg.exe beside Go!GrabFrame.')
    r=subprocess.run([exe]+args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,**spopts())
    if r.returncode:
        raise RuntimeError('FFmpeg failed:\n\n'+'\n'.join(r.stderr.strip().splitlines()[-12:]))
    return r

def extract_first_frame(video):
    out=os.path.splitext(video)[0]+'_first.png'
    run_ffmpeg(['-y','-i',video,'-map','0:v:0','-frames:v','1',out]); return out

def decode_end(video):
    d=tempfile.mkdtemp(prefix='gograbframe_'); pattern=os.path.join(d,'frame_%09d.png')
    try:
        run_ffmpeg(['-y','-sseof','-2','-i',video,'-map','0:v:0','-fps_mode','passthrough',pattern])
        frames=sorted(os.path.join(d,n) for n in os.listdir(d) if n.startswith('frame_') and n.endswith('.png'))
        if not frames: raise RuntimeError('No frames were returned from the end of the video.')
        return d,frames
    except Exception:
        shutil.rmtree(d,ignore_errors=True); raise

def get_final_frames(video,count=4):
    d,frames=decode_end(video); return d,list(deque(frames,maxlen=count))

def extract_last_frame(video):
    d=None
    try:
        d,frames=get_final_frames(video,1); out=os.path.splitext(video)[0]+'_last.png'; shutil.copy2(frames[-1],out); return out
    finally:
        if d: shutil.rmtree(d,ignore_errors=True)

class App(BaseTk):
    def __init__(self):
        super().__init__(); self.title(APP_TITLE); self.geometry('860x580'); self.minsize(700,500)
        self.files=[]; self.first=tk.BooleanVar(value=True); self.last=tk.BooleanVar(value=True); self.dark=tk.BooleanVar(value=False)
        self.status=tk.StringVar(value='READY // DROP OR ADD A VIDEO'); self.widgets=[]; self.lines=[]; self.preview_windows=[]
        self.build(); self.apply_theme()

    def add_line(self,parent,color_key):
        c=tk.Frame(parent,height=1); c.pack(fill='x',pady=(4,10)); self.lines.append((c,color_key)); return c
    def section_label(self,parent,text,color):
        row=tk.Frame(parent); row.pack(fill='x',pady=(10,0)); self.widgets.append((row,'panel'))
        lab=tk.Label(row,text=text,font=('Consolas',9,'bold'),anchor='w'); lab.pack(side='left'); self.widgets.append((lab,'text'))
        self.add_line(parent,color)
    def build(self):
        root=tk.Frame(self,padx=24,pady=20); root.pack(fill='both',expand=True); self.widgets.append((root,'bg'))
        head=tk.Frame(root); head.pack(fill='x'); self.widgets.append((head,'bg'))
        title=tk.Label(head,text='Go!GrabFrame',font=('Segoe UI',25,'bold')); title.pack(side='left'); self.widgets.append((title,'text'))
        tag=tk.Label(head,text='  VIDEO FRAME UTILITY // AI CONTINUATION',font=('Consolas',9)); tag.pack(side='left',anchor='s',pady=(0,5)); self.widgets.append((tag,'muted'))
        self.toggle=tk.Button(head,text='DARK // OFF',command=self.toggle_theme,font=('Consolas',9,'bold'),bd=1,padx=10,pady=4); self.toggle.pack(side='right')
        self.section_label(root,'SOURCE // VIDEO','cyan')
        panel=tk.Frame(root,padx=12,pady=10,highlightthickness=1); panel.pack(fill='both',expand=True); self.widgets.append((panel,'panel'))
        drop=tk.Label(panel,text='DROP VIDEO HERE  >>  MP4 / MOV / MKV / AVI / WEBM / M4V',font=('Consolas',10,'bold')); drop.pack(anchor='w',pady=(0,8)); self.widgets.append((drop,'text'))
        self.listbox=tk.Listbox(panel,height=9,font=('Consolas',9),bd=0,highlightthickness=1,selectmode=tk.EXTENDED); self.listbox.pack(fill='both',expand=True)
        if DRAG_DROP_AVAILABLE:
            self.listbox.drop_target_register(DND_FILES); self.listbox.dnd_bind('<<Drop>>',lambda e:self.add_files(self.tk.splitlist(e.data)))
        add=tk.Button(panel,text='[ + ADD VIDEOS ]',command=self.choose,font=('Consolas',9,'bold'),bd=1); add.pack(anchor='e',pady=(8,0)); self.widgets.append((add,'button'))
        self.section_label(root,'OUTPUT // FRAME','pink')
        opts=tk.Frame(root); opts.pack(fill='x'); self.widgets.append((opts,'bg'))
        cb1=tk.Checkbutton(opts,text='FIRST FRAME',variable=self.first,font=('Consolas',9)); cb1.pack(side='left'); self.widgets.append((cb1,'check'))
        cb2=tk.Checkbutton(opts,text='LAST FRAME',variable=self.last,font=('Consolas',9)); cb2.pack(side='left',padx=15); self.widgets.append((cb2,'check'))
        for txt,cmd,col in [('[ EXTRACT ]',self.extract,'mint'),('[ LAST 4 >> ]',self.preview,'lav'),('[ CLEAR ]',self.clear,'yellow')]:
            b=tk.Button(opts,text=txt,command=cmd,font=('Consolas',9,'bold'),bd=1,padx=10,pady=4); b.pack(side='right',padx=(6,0)); self.widgets.append((b,col))
        self.section_label(root,'STATUS // SYSTEM','mint')
        stat=tk.Label(root,textvariable=self.status,font=('Consolas',9),anchor='w'); stat.pack(fill='x'); self.widgets.append((stat,'muted'))

    def apply_theme(self):
        t=THEMES['dark' if self.dark.get() else 'light']; self.configure(bg=t['bg'])
        for w,role in self.widgets:
            try:
                if role in ('bg','panel'): w.configure(bg=t[role])
                elif role=='text': w.configure(bg=t.get('panel',t['bg']) if isinstance(w,tk.Label) else t['bg'],fg=t['text'])
                elif role=='muted': w.configure(bg=t['bg'],fg=t['muted'])
                elif role=='button': w.configure(bg=t['panel'],fg=t['text'],activebackground=t['select'],activeforeground=t['text'],highlightbackground=t['cyan'])
                elif role=='check': w.configure(bg=t['bg'],fg=t['text'],selectcolor=t['input'],activebackground=t['bg'],activeforeground=t['text'])
                else: w.configure(bg=t['panel'],fg=t[role],activebackground=t['select'],activeforeground=t['text'])
            except tk.TclError: pass
        for w,key in self.lines: w.configure(bg=t[key])
        self.listbox.configure(bg=t['input'],fg=t['text'],selectbackground=t['select'],selectforeground=t['text'],highlightbackground=t['cyan'],highlightcolor=t['cyan'])
        self.toggle.configure(text='DARK // ON' if self.dark.get() else 'DARK // OFF',bg=t['panel'],fg=t['text'],activebackground=t['select'],activeforeground=t['text'])
        for p in list(self.preview_windows):
            if p.winfo_exists(): self.theme_preview(p,t)

    def toggle_theme(self): self.dark.set(not self.dark.get()); self.apply_theme()
    def choose(self): self.add_files(filedialog.askopenfilenames(filetypes=[('Video files','*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),('All files','*.*')]))
    def add_files(self,paths):
        for p in paths:
            p=os.path.abspath(p)
            if os.path.isfile(p) and os.path.splitext(p)[1].lower() in VIDEO_EXTENSIONS and p not in self.files:
                self.files.append(p); self.listbox.insert(tk.END,p)
        self.status.set(f'READY // {len(self.files)} VIDEO(S) LOADED')
    def clear(self): self.files.clear(); self.listbox.delete(0,tk.END); self.status.set('READY // DROP OR ADD A VIDEO')
    def selected(self):
        if not self.files:return None
        s=self.listbox.curselection(); return self.files[s[0]] if s else self.files[0]
    def extract(self):
        if not self.files: return messagebox.showinfo(APP_TITLE,'Add at least one video first.')
        if not self.first.get() and not self.last.get(): return messagebox.showinfo(APP_TITLE,'Select FIRST FRAME and/or LAST FRAME.')
        try:
            self.config(cursor='watch')
            for i,v in enumerate(self.files,1):
                self.status.set(f'PROCESSING // {i}/{len(self.files)} // {os.path.basename(v)}'); self.update_idletasks()
                if self.first.get(): extract_first_frame(v)
                if self.last.get(): extract_last_frame(v)
            self.status.set(f'COMPLETE // {len(self.files)} VIDEO(S) PROCESSED'); messagebox.showinfo(APP_TITLE,'Done. Frames were saved beside the source video.')
        except Exception as e: self.status.set('ERROR // FFMPEG'); messagebox.showerror(APP_TITLE,str(e))
        finally: self.config(cursor='')

    def preview(self):
        v=self.selected()
        if not v:return messagebox.showinfo(APP_TITLE,'Add a video first.')
        if Image is None:return messagebox.showerror(APP_TITLE,'Pillow is required. Run: pip install Pillow')
        try:
            self.status.set('READING // FINAL FOUR FRAMES'); self.update_idletasks(); d,frames=get_final_frames(v,4); self.show_preview(v,d,frames); self.status.set('READY // FINAL FOUR FRAMES')
        except Exception as e: self.status.set('ERROR // PREVIEW'); messagebox.showerror(APP_TITLE,str(e))

    def show_preview(self,video,tempdir,frames):
        p=tk.Toplevel(self); p.title('Go!GrabFrame // FRAME SELECT'); p.geometry('1120x470'); p.minsize(760,380); p.photos=[]; p.selected=None; p.tempdir=tempdir; self.preview_windows.append(p)
        outer=tk.Frame(p,padx=18,pady=16,name='outer'); outer.pack(fill='both',expand=True)
        h=tk.Label(outer,text='CONTINUATION // SELECT FRAME',font=('Consolas',14,'bold'),name='head'); h.pack(anchor='w')
        sub=tk.Label(outer,text=os.path.basename(video),font=('Consolas',9),name='sub'); sub.pack(anchor='w',pady=(2,8))
        line=tk.Frame(outer,height=1,name='line'); line.pack(fill='x',pady=(0,12))
        row=tk.Frame(outer,name='row'); row.pack(fill='both',expand=True)
        info=tk.StringVar(value='SELECT // click the cleanest continuation frame'); buttons=[]
        def choose(path,label,b):
            p.selected=path
            for x in buttons:x.configure(highlightthickness=1)
            b.configure(highlightthickness=3); info.set('SELECTED // '+label); save.configure(state='normal')
        n=len(frames)
        for i,path in enumerate(frames):
            label='FRAME // END' if i==n-1 else f'FRAME // -{n-i-1:02d}'
            cell=tk.Frame(row,name=f'cell{i}'); cell.pack(side='left',fill='both',expand=True,padx=5)
            lab=tk.Label(cell,text=label,font=('Consolas',9,'bold'),name=f'label{i}'); lab.pack(anchor='w')
            im=Image.open(path); im.thumbnail((250,245)); ph=ImageTk.PhotoImage(im.copy()); p.photos.append(ph)
            b=tk.Button(cell,image=ph,bd=0,highlightthickness=1,name=f'img{i}'); b.configure(command=lambda q=path,l=label,x=b:choose(q,l,x)); b.pack(pady=7); buttons.append(b)
        bottom=tk.Frame(outer,name='bottom'); bottom.pack(fill='x',pady=(10,0))
        il=tk.Label(bottom,textvariable=info,font=('Consolas',9),name='info'); il.pack(side='left')
        def saveit():
            if not p.selected:return
            out=os.path.splitext(video)[0]+'_CONTINUE.png'; shutil.copy2(p.selected,out); info.set('SAVED // '+os.path.basename(out)); self.status.set('SAVED // '+os.path.basename(out))
        save=tk.Button(bottom,text='[ SAVE >> CONTINUE ]',command=saveit,state='disabled',font=('Consolas',9,'bold'),name='save'); save.pack(side='right')
        def close(): shutil.rmtree(tempdir,ignore_errors=True); self.preview_windows.remove(p) if p in self.preview_windows else None; p.destroy()
        p.protocol('WM_DELETE_WINDOW',close); self.theme_preview(p,THEMES['dark' if self.dark.get() else 'light'])

    def theme_preview(self,p,t):
        try:
            p.configure(bg=t['bg']); outer=p.nametowidget('outer'); outer.configure(bg=t['bg']);
            p.nametowidget('outer.head').configure(bg=t['bg'],fg=t['text']); p.nametowidget('outer.sub').configure(bg=t['bg'],fg=t['muted']); p.nametowidget('outer.line').configure(bg=t['pink']); row=p.nametowidget('outer.row'); row.configure(bg=t['bg'])
            colors=['cyan','pink','lav','mint']
            for i in range(4):
                try:
                    cell=p.nametowidget(f'outer.row.cell{i}'); cell.configure(bg=t['panel']); p.nametowidget(f'outer.row.cell{i}.label{i}').configure(bg=t['panel'],fg=t[colors[i]])
                    p.nametowidget(f'outer.row.cell{i}.img{i}').configure(bg=t['panel'],activebackground=t['panel'],highlightbackground=t[colors[i]],highlightcolor=t[colors[i]])
                except tk.TclError: pass
            bottom=p.nametowidget('outer.bottom'); bottom.configure(bg=t['bg']); p.nametowidget('outer.bottom.info').configure(bg=t['bg'],fg=t['muted']); p.nametowidget('outer.bottom.save').configure(bg=t['panel'],fg=t['text'],activebackground=t['select'],activeforeground=t['text'])
        except tk.TclError: pass

if __name__=='__main__': App().mainloop()
