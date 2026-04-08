import tkinter as tk
import threading, math, json, serial, serial.tools.list_ports
from collections import deque

BG="#0A0E1A"; PANEL="#111827"; GRID="#1A2235"
TRAIL="#00E5FF"; TRAIL2="#0066AA"; ACCENT="#00E5FF"
RED="#FF4C6A"; GREEN="#00FF9F"; GRAY="#4A5568"; DIM="#64748B"

W_MAP, H_MAP = 630, 630
CX, CY = W_MAP//2, H_MAP//2
CELL = 40

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Malvavisco BT")
        self.configure(bg=BG); self.resizable(False, False)

        self.world_x    = 0.0
        self.world_y    = 0.0
        self.heading    = 0.0
        self.path_world = deque([(0.0, 0.0)], maxlen=2000)
        self.vista_x    = 0.0
        self.vista_y    = 0.0
        self.escala     = 1.0
        self.modo_libre = False
        self.sensors    = {"izq":0,"cen":0,"der":0}
        self.direction  = "S"
        self.packets    = 0
        self.connected  = False
        self.serial     = None

        self._build()
        self._animate()

    def _build(self):
        self.canvas = tk.Canvas(self, width=W_MAP, height=H_MAP,
                                bg=BG, highlightthickness=0)
        self.canvas.grid(row=0, column=0, padx=(16,8), pady=16)

        p = tk.Frame(self, bg=PANEL, width=230)
        p.grid(row=0, column=1, sticky="nsew", padx=(0,16), pady=16)
        p.grid_propagate(False)
        pad = dict(padx=16, pady=6, anchor="w")

        tk.Label(p, text="ROBOT", bg=PANEL, fg=ACCENT,
                 font=("Courier New",22,"bold")).pack(**pad)
        tk.Label(p, text="DIAGRAMA DE RUTA", bg=PANEL, fg=DIM,
                 font=("Courier New",9)).pack(padx=16, anchor="w")
        self._sep(p)

        tk.Label(p, text="PUERTO COM", bg=PANEL, fg=DIM,
                 font=("Courier New",8)).pack(padx=16, anchor="w")
        self.port_var  = tk.StringVar(value="Seleccionar...")
        self.port_menu = tk.OptionMenu(p, self.port_var, "Seleccionar...")
        self.port_menu.config(bg=PANEL, fg="white",
                              font=("Courier New",9), highlightthickness=0)
        self.port_menu.pack(padx=16, fill="x", pady=4)
        self._btn(p, "↻  ACTUALIZAR", self._refresh_ports, GRAY)
        self._sep(p)

        self.btn = self._btn(p, "⚡  CONECTAR", self._toggle, ACCENT)
        self._btn(p, "↺  RESET", self._reset, GRAY)
        self._btn(p, "⊙  CENTRAR ROBOT", self._centrar_robot, ACCENT)
        self._btn(p, "⊞  VER TODO", self._ver_todo, GRAY)
        self._sep(p)

        self.lbl_st = tk.Label(p, text="●  Desconectado", bg=PANEL,
                               fg=RED, font=("Courier New",10,"bold"))
        self.lbl_st.pack(**pad)
        self.lbl_dir = tk.Label(p, text="—", bg=PANEL, fg="white",
                                font=("Courier New",28,"bold"))
        self.lbl_dir.pack(padx=16, anchor="w")
        self.lbl_dir2 = tk.Label(p, text="ESPERANDO", bg=PANEL, fg=DIM,
                                 font=("Courier New",8))
        self.lbl_dir2.pack(padx=16, anchor="w")
        self._sep(p)

        tk.Label(p, text="IZQ    CEN    DER", bg=PANEL, fg=DIM,
                 font=("Courier New",8)).pack(padx=16, anchor="w")
        sf = tk.Frame(p, bg=PANEL); sf.pack(padx=16, pady=6)
        self.leds = []
        for _ in range(3):
            c = tk.Canvas(sf, width=36, height=36, bg=PANEL,
                          highlightthickness=0)
            c.pack(side="left", padx=6)
            oid = c.create_oval(4,4,32,32, fill=GRAY, outline="")
            self.leds.append((c, oid))
        self._sep(p)

        self.lbl_pk = self._stat(p, "Paquetes")
        self.lbl_pt = self._stat(p, "Segmentos")
        self._stats_loop()
        self._refresh_ports()

    def _sep(self, p):
        tk.Frame(p, bg=GRID, height=1).pack(fill="x", pady=8)

    def _btn(self, p, t, cmd, col):
        b = tk.Button(p, text=t, command=cmd, bg=col, fg=BG,
                      font=("Courier New",10,"bold"),
                      relief="flat", bd=0, pady=8, cursor="hand2")
        b.pack(padx=16, fill="x", pady=4)
        return b

    def _stat(self, p, label):
        f = tk.Frame(p, bg=PANEL); f.pack(padx=16, fill="x", pady=2)
        tk.Label(f, text=label, bg=PANEL, fg=DIM,
                 font=("Courier New",8), width=10, anchor="w").pack(side="left")
        v = tk.Label(f, text="0", bg=PANEL, fg="white",
                     font=("Courier New",9,"bold"))
        v.pack(side="right")
        return v

    def _refresh_ports(self):
        ports = [p.device for p in serial.tools.list_ports.comports()]
        menu  = self.port_menu["menu"]
        menu.delete(0, "end")
        if not ports:
            menu.add_command(label="Sin puertos",
                             command=lambda: self.port_var.set("Sin puertos"))
            self.port_var.set("Sin puertos")
        else:
            for port in ports:
                menu.add_command(label=port,
                                 command=lambda p=port: self.port_var.set(p))
            self.port_var.set(ports[0])

    def _world_to_screen(self, wx, wy):
        cx = self.vista_x if self.modo_libre else self.world_x
        cy = self.vista_y if self.modo_libre else self.world_y
        sx = CX + (wx - cx) * CELL * self.escala
        sy = CY + (wy - cy) * CELL * self.escala
        return sx, sy

    def _draw_grid(self):
        cx = self.vista_x if self.modo_libre else self.world_x
        cy = self.vista_y if self.modo_libre else self.world_y
        cell = max(CELL * self.escala, 1)
        ox = (cx * cell) % cell
        oy = (cy * cell) % cell
        for x in range(-int(cell), W_MAP + int(cell), int(cell)):
            self.canvas.create_line(x + ox % cell, 0,
                                    x + ox % cell, H_MAP,
                                    fill=GRID, dash=(1,8))
        for y in range(-int(cell), H_MAP + int(cell), int(cell)):
            self.canvas.create_line(0, y + oy % cell,
                                    W_MAP, y + oy % cell,
                                    fill=GRID, dash=(1,8))
        self.canvas.create_line(CX-12, CY, CX+12, CY, fill=ACCENT, width=1)
        self.canvas.create_line(CX, CY-12, CX, CY+12, fill=ACCENT, width=1)

    def _animate(self):
        self.canvas.delete("all")
        self._draw_grid()

        pts = [self._world_to_screen(wx, wy) for wx, wy in self.path_world]
        n   = len(pts)

        for i in range(1, n):
            t = i / max(n-1, 1)
            c = self._lerp(TRAIL2, TRAIL, t)
            w = 2 + t * 3
            self.canvas.create_line(
                pts[i-1][0], pts[i-1][1],
                pts[i][0],   pts[i][1],
                fill=c, width=w, capstyle="round", joinstyle="round")

        if pts:
            x0, y0 = pts[0]
            self.canvas.create_oval(x0-5, y0-5, x0+5, y0+5,
                                    fill=GREEN, outline="")
            self.canvas.create_text(x0+14, y0, text="INICIO",
                                    fill=GREEN, font=("Courier New",7))

        if not self.modo_libre:
            for gr in [18, 12]:
                self.canvas.create_oval(CX-gr, CY-gr, CX+gr, CY+gr,
                                        fill="", outline=ACCENT,
                                        width=1 if gr==18 else 2)
            a = math.radians(self.heading); r = 9; tri = []
            for da in [0, 145, 215]:
                ag = a + math.radians(da)
                tri += [CX + r*math.sin(ag), CY - r*math.cos(ag)]
            self.canvas.create_polygon(tri, fill="white", outline=ACCENT, width=2)
            self.canvas.create_text(10, 10, text="📍 GPS",
                                    fill=DIM, font=("Courier New",8), anchor="nw")
        else:
            rx, ry = self._world_to_screen(self.world_x, self.world_y)
            for gr in [14, 9]:
                self.canvas.create_oval(rx-gr, ry-gr, rx+gr, ry+gr,
                                        fill="", outline=ACCENT,
                                        width=1 if gr==14 else 2)
            a = math.radians(self.heading); r = 7; tri = []
            for da in [0, 145, 215]:
                ag = a + math.radians(da)
                tri += [rx + r*math.sin(ag), ry - r*math.cos(ag)]
            self.canvas.create_polygon(tri, fill="white", outline=ACCENT, width=2)
            self.canvas.create_text(10, 10, text="🔍 VISTA LIBRE",
                                    fill=DIM, font=("Courier New",8), anchor="nw")

        self.after(30, self._animate)

    def _lerp(self, c1, c2, t):
        h = lambda c: [int(c[i:i+2], 16) for i in (1,3,5)]
        r1,g1,b1 = h(c1); r2,g2,b2 = h(c2)
        return (f"#{int(r1+(r2-r1)*t):02x}"
                f"{int(g1+(g2-g1)*t):02x}"
                f"{int(b1+(b2-b1)*t):02x}")

    def _on_data(self):
        SPEED       = 8.0
        DEG_PER_ERR = 1.5
        UMBRAL_GIRO = 12
        izq_count   = 0
        der_count   = 0

        while self.connected:
            try:
                line = self.serial.readline().decode(errors="ignore").strip()
                if not line: continue
                d = json.loads(line)
                self.sensors = {k: d.get(k,0) for k in ("izq","cen","der")}

                err = d.get("err", 0)
                dt  = max(5, min(d.get("dt", 10), 100))
                izq = self.sensors["izq"]
                cen = self.sensors["cen"]
                der = self.sensors["der"]

                if izq and not der:
                    izq_count += 1
                    der_count  = max(0, der_count - 1)
                elif der and not izq:
                    der_count += 1
                    izq_count  = max(0, izq_count - 1)
                elif not izq and not cen and not der:
                    pass
                else:
                    izq_count = max(0, izq_count - 2)
                    der_count = max(0, der_count - 2)

                if izq_count >= UMBRAL_GIRO:
                    intensidad = min(izq_count / UMBRAL_GIRO, 2.0)
                    giro = -DEG_PER_ERR * intensidad * (dt / 10.0)
                    self.direction = "L"
                elif der_count >= UMBRAL_GIRO:
                    intensidad = min(der_count / UMBRAL_GIRO, 2.0)
                    giro = DEG_PER_ERR * intensidad * (dt / 10.0)
                    self.direction = "R"
                elif cen:
                    giro = err * 0.05 * (dt / 10.0)
                    self.direction = "F"
                else:
                    giro = 0
                    self.direction = "S"

                self.heading = (self.heading + giro) % 360
                self.packets += 1
                dist = SPEED * (dt / 1000.0)

                if self.direction != "S":
                    rad = math.radians(self.heading)
                    self.world_x += math.sin(rad) * dist
                    self.world_y -= math.cos(rad) * dist
                    self.path_world.append((self.world_x, self.world_y))

                self.after(0, self._update_ui)
            except:
                continue

    def _update_ui(self):
        keys = ["izq","cen","der"]
        for i,(c,cid) in enumerate(self.leds):
            on = self.sensors[keys[i]]
            c.itemconfig(cid, fill=ACCENT if on else GRAY,
                         outline=TRAIL2 if on else "")
        icons = {"F":"↑","L":"↖","R":"↗","S":"■"}
        names = {"F":"ADELANTE","L":"GIRANDO IZQ","R":"GIRANDO DER","S":"BUSCANDO"}
        self.lbl_dir.config(text=icons.get(self.direction,"—"))
        self.lbl_dir2.config(text=names.get(self.direction,""))

    def _stats_loop(self):
        self.lbl_pk.config(text=str(self.packets))
        self.lbl_pt.config(text=str(len(self.path_world)))
        self.after(500, self._stats_loop)

    def _centrar_robot(self):
        self.vista_x    = self.world_x
        self.vista_y    = self.world_y
        self.escala     = 1.0
        self.modo_libre = False

    def _ver_todo(self):
        if len(self.path_world) < 2:
            return
        xs = [p[0] for p in self.path_world]
        ys = [p[1] for p in self.path_world]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        rango_x = max(max_x - min_x, 1)
        rango_y = max(max_y - min_y, 1)
        escala_x = (W_MAP * 0.8) / (rango_x * CELL)
        escala_y = (H_MAP * 0.8) / (rango_y * CELL)
        self.escala     = min(escala_x, escala_y, 3.0)
        self.vista_x    = (min_x + max_x) / 2
        self.vista_y    = (min_y + max_y) / 2
        self.modo_libre = True

    def _toggle(self):
        if not self.connected: self._connect()
        else: self._disconnect()

    def _connect(self):
        port = self.port_var.get()
        if port in ("Seleccionar...", "Sin puertos"):
            self.lbl_st.config(text="● Selecciona un puerto", fg="yellow")
            return
        try:
            self.serial = serial.Serial(port, baudrate=9600, timeout=1)
            self.connected = True
            self.lbl_st.config(text="● Conectado", fg=GREEN)
            self.btn.config(text="✕  DESCONECTAR", bg=RED)
            threading.Thread(target=self._on_data, daemon=True).start()
        except Exception as e:
            self.lbl_st.config(text=f"● Error: {e}", fg=RED)

    def _disconnect(self):
        self.connected = False
        if self.serial: self.serial.close()
        self.lbl_st.config(text="● Desconectado", fg=RED)
        self.btn.config(text="⚡  CONECTAR", bg=ACCENT)

    def _reset(self):
        self.path_world = deque([(0.0, 0.0)], maxlen=2000)
        self.world_x    = 0.0
        self.world_y    = 0.0
        self.heading    = 0.0
        self.packets    = 0
        self.modo_libre = False
        self.escala     = 1.0

App().mainloop()