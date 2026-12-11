import tkinter as tk
from PIL import Image, ImageDraw, ImageTk, ImageGrab

KEY = "#010205"
root = tk.Tk(); root.configure(bg="#204020"); root.geometry("400x300+200+200")
top = tk.Toplevel(root); top.overrideredirect(True); top.configure(bg=KEY)
top.attributes("-transparentcolor", KEY); top.attributes("-topmost", True)
top.geometry("100x100+320+320")
canvas = tk.Canvas(top, width=100, height=100, bg=KEY, highlightthickness=0, bd=0)
canvas.pack()
img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.ellipse([30, 30, 70, 70], fill=(255, 60, 60, 255))
d.ellipse([10, 10, 90, 90], fill=(255, 200, 60, 30))
photo = ImageTk.PhotoImage(img)
canvas.create_image(0, 0, image=photo, anchor="nw")
root.update(); root.after(400, root.quit); root.mainloop()
shot = ImageGrab.grab(bbox=(320, 320, 420, 420))
print("corner", shot.getpixel((2, 2)), "glow", shot.getpixel((12, 12)), "centre", shot.getpixel((50, 50)))
shot.save("_mockups/shots/probe_image_alpha.png")
root.destroy()
