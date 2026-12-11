import tkinter as tk
from PIL import ImageGrab

KEY = "#010205"
root = tk.Tk()
root.configure(bg="#204020")
root.geometry("400x300+200+200")
top = tk.Toplevel(root)
top.overrideredirect(True)
top.configure(bg=KEY)
top.attributes("-transparentcolor", KEY)
top.attributes("-topmost", True)
top.geometry("160x160+300+300")
canvas = tk.Canvas(top, width=160, height=160, bg=KEY, highlightthickness=0, bd=0)
canvas.pack()
canvas.create_oval(40, 40, 120, 120, fill="#ff4040", outline="")
root.update()
root.after(500, root.quit)
root.mainloop()
shot = ImageGrab.grab(bbox=(300, 300, 460, 460))
shot.save("_mockups/shots/probe_transparent.png")
print(shot.getpixel((5, 5)), shot.getpixel((80, 80)))
root.destroy()
