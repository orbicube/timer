import pyglet
import pathlib
import sys, os
from os import path

import datetime
from zoneinfo import ZoneInfo

if getattr(sys, 'frozen', False):
    w_dir = pathlib.Path(sys._MEIPASS).parent
else:
    w_dir = os.path.dirname(os.path.abspath(__file__))

import tomllib
with open(path.join(w_dir, "settings.toml"), "rb") as f:
    settings = tomllib.load(f)
s_window = settings["window"]
s_timer = settings["timer"]

def clean_files(extras: tuple = None):
    files = ["add", "reset", "custom"]
    files.extend(s_timer["values"].keys())
    if extras:
        for e in extras:
            files.append(e)

    for f in files:
        if pathlib.Path(path.join(w_dir, f)).is_file():
            os.remove(path.join(w_dir, f))  

def seconds(seconds: int|float):
    # Converts seconds into the beats equivalent
    if s_timer["beats"] and s_timer["convert"]:
        seconds *= 1.1574

    return seconds


class Timer:

    def __init__(self):
        self.batch = pyglet.graphics.Batch()

        self.digits = []
        self.active = False

        self.cap = s_timer["cap"]
        self.cap_reached = False

        self.last_seconds = 0

        if s_timer["resume"]:
            try:
                with open(path.join(w_dir, "current.txt")) as f:
                    str_time = f.read()

                if ":" in str_time: # Timer was saved as seconds
                    self.seconds = sum(x * float(t) for x, t in zip([1, 60, 3600], reversed(str_time.split(":"))))
                    if s_timer["beats"]: # Converting seconds to centibeats
                        self.seconds *= 1.1574

                else: # Timer was saved as beats
                    self.seconds = float(str_time) * 100
                    if not s_timer["beats"]: # Converting centibeats to seconds
                        self.seconds *= 0.864

            except:
                print("Resume failed")
                self.seconds = seconds(float(s_timer["seconds"]))

        elif s_timer["use_date"]:
            curr_time = datetime.datetime.now(
                tz=ZoneInfo(s_timer["timezone"]))

            date_timer = datetime.datetime.fromisoformat(s_timer["countdown_date"])
            date_timer = date_timer.replace(tzinfo=ZoneInfo(s_timer["timezone"]))

            diff = date_timer - curr_time
            if diff.total_seconds() > 0:
                self.seconds = diff.total_seconds()
            else:
                self.seconds = seconds(float(s_timer["seconds"]))

            with open(path.join(w_dir, "run"), 'w') as f:
                f.write("")

        else:
            self.seconds = seconds(float(s_timer["seconds"]))

        if self.cap and s_timer["cumulative"]:
            self.cap -= self.seconds

        for i in range(0,2):
            for j in range(0,4):
                new_label = pyglet.text.Label(
                    '0', x=300*j, y=600-(i*400), width=300,
                    font_name=settings["font"]["name"],
                    font_size=settings["font"]["size"],
                    align='center', anchor_y='center',
                    color=tuple(settings["font"]["color"]),
                    depth_sorting=True,
                    batch=self.batch)
                #new_label.set_style("background_color", (0,0,0,0))
                self.digits.append(new_label)


    def update(self):

        if self.seconds == self.last_seconds:
            return
        else:
            self.last_seconds = self.seconds

        # Cap at 9999:99:99 - it will still count above that just not show it
        if self.seconds > 35999999:
            disp_seconds = 35999999
        else:
            disp_seconds = int(self.seconds)

        if self.active:
            with open(path.join(w_dir, "current.txt"), 'w') as f:
                if s_timer["beats"]:
                    tdelta = f"{self.seconds/100:.2f}"
                else:
                    t_hours, rem = divmod(self.seconds, 3600)
                    t_minutes, t_seconds = divmod(rem, 60)
                    tdelta = f"{int(t_hours):02d}:{int(t_minutes):02d}:{int(t_seconds):02d}"

                f.write(tdelta)

        # separate seconds into each digit
        if s_timer["beats"]:
            minutes = disp_seconds // 100
            rem_seconds = disp_seconds - (minutes * 100)
        else:
            minutes = disp_seconds // 60
            rem_seconds = disp_seconds - (minutes * 60)

        if s_timer["hours"] and not s_timer["beats"]:
            hours = minutes // 60
            rem_minutes = minutes - (hours * 60)
            digit_list = [hours//1000, hours//100 % 100,
                hours//10 % 10, hours % 10,
                rem_minutes//10 % 10, rem_minutes % 10,
                rem_seconds // 10, rem_seconds % 10]
        else:
            digit_list = [minutes//100000,
                minutes//10000 % 10000, minutes//1000 % 1000,
                minutes//100 % 100, minutes//10 % 10, minutes % 10,
                rem_seconds//10, rem_seconds % 10]

        for i in range(0,8):
            self.digits[i].text = str(digit_list[i])

            if self.active:
                if self.cap_reached:
                    self.digits[i].color = settings["font"]["cap_color"]


    def deactivate(self):
        self.active = False
        for i in range(8):
            self.digits[i].color = settings["font"]["inactive_color"]


    def activate(self):
        self.active = True
        for i in range(8):
            self.digits[i].color = settings["font"]["color"]


    def add_time(self, add_seconds: int):

        if self.cap_reached:
            return
        elif s_timer["lock_when_stopped"] and not self.active:
            return

        if self.cap:
            if s_timer["cumulative"]:
                if add_seconds > self.cap:
                    self.seconds += self.cap
                    self.cap = 0
                    self.cap_reached = True
                    with open(path.join(w_dir, "cap.txt"), 'w') as f:
                        f.write(s_timer["cap_reached"])
                else:
                    self.seconds += add_seconds
                    if add_seconds > 0:
                        self.cap -= add_seconds

            else:
                if (self.seconds + add_seconds) > self.cap:
                    self.seconds = self.cap
                else:
                    self.seconds += add_seconds
        else:
            self.seconds += add_seconds

        # Since you can remove time this way, stop it if it will go negative
        if self.seconds <= s_timer["stop_point"]:
            self.seconds = s_timer["stop_point"]


class Window(pyglet.window.Window):

    def __init__(self):
        super().__init__(width=1200, height=800,
            vsync=False, caption="timer",
            style=f"{'transparent' if s_window['transparent'] else 'dialog'}")      

        self.timer = Timer()

        # run tick() every second
        if s_timer["beats"]:
            pyglet.clock.schedule_interval(self.tick, 0.864)
        else:
            pyglet.clock.schedule_interval(self.tick, 1)


    def tick(self, dt):
        if self.timer.active:
            if self.timer.seconds <= s_timer["stop_point"]:
                self.timer.deactivate()
                os.remove(path.join(w_dir, "run"))

                if settings["alarm"]["enabled"]:
                    alarm = pyglet.media.load_audio(
                        path.join(w_dir, settings["alarm"]["file"]))
                    alarm.play().volume = settings["alarm"]["volume"] 

            else:  
                self.timer.seconds -= 1

            self.timer.update()


    def on_draw(self):
        self.clear()

        if pathlib.Path(path.join(w_dir, "run")).is_file():
            self.timer.activate()
        else:
            self.timer.deactivate()

        if pathlib.Path(path.join(w_dir, "add")).is_file():
            self.timer.add_time(seconds(s_timer["seconds"]))

        if pathlib.Path(path.join(w_dir, "custom")).is_file():
            with open(path.join(w_dir, "custom")) as f:
                # If file doesn't have an integer in it, just ignore it
                try:
                    self.timer.add_time(seconds(int(f.readline())))
                except:
                    pass

                
        if pathlib.Path(path.join(w_dir, "reset")).is_file():
            # Create new timer with settings
            self.timer = Timer()

            # Turn it off if it was on
            if pathlib.Path(path.join(w_dir, "run")).is_file():
                os.remove(path.join(w_dir, "run"))

        for v in s_timer["values"].keys():
            if pathlib.Path(path.join(w_dir, v)).is_file():
                with open(path.join(w_dir, v)) as f:
                    lines = []
                    for line in f:
                        lines.append(line)

                try:
                    add_time = float(lines[0]) * s_timer["values"][v]

                    if len(lines) > 1 and s_timer["multiplier"]:
                        try:
                            add_time *= float(lines[1])
                        except:
                            pass

                    self.timer.add_time(seconds(add_time))
                except:
                    pass

        self.timer.update()
        with self.timer.batch.draw_with_options() as o:
            if s_window["transparent"]:
                o.clear_color = (0,0,0,0)
            else:
                o.clear_color = (s_window["bg_color"][0],
                    s_window["bg_color"][1],
                    s_window["bg_color"][2], 255)
        #self.timer.batch.draw()

        clean_files()

clean_files(extras=("run", "cap.txt"))
window = Window()

pyglet.app.run(1/60)