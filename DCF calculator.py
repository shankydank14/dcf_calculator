import customtkinter as ctk
from tkinter import messagebox, filedialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from mpl_toolkits.mplot3d import Axes3D
import matplotlib.patches as mpatches
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import json
from datetime import datetime

# --- DESIGN SYSTEM ---
THEMES = {
    "Light": {
        "bg": "#FFFFFF",
        "panel": "#F5F8FA",
        "input": "#FFFFFF",
        "text": "#000000",
        "subtext": "#5D6D7E",
        "accent": "#00C805",
        "accent_2": "#007AFF",
        "border": "#E1E4E8",
    },
    "Dark": {
        "bg": "#0E1117",
        "panel": "#161B22",
        "input": "#21262D",
        "text": "#FFFFFF",
        "subtext": "#8B949E",
        "accent": "#00E096",
        "accent_2": "#2962FF",
        "border": "#30363D",
    }
}

# Color palette for multiple companies
COMPANY_COLORS = ['#2962FF', '#00E096', '#FF6B6B', '#FFD93D', '#A855F7', '#F97316', '#14B8A6', '#EC4899']

class DesignDCF:
    def __init__(self):
        self.mode = "Dark"
        self.colors = THEMES[self.mode]
        
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("Multi-Company Valuation Terminal")
        self.root.geometry("1650x1000")
        
        # State
        self.inputs = {}
        self.canvas = None
        self.scenario_data = self._get_default_data()
        self.current_scenario = "Base"
        self.ticker = "ZETA"
        self.view_mode = "2D"  # Default to 2D
        
        # Multi-company comparison
        self.companies = {}  # {ticker: {inputs, results}}
        self.current_company = None

        # Layout
        self.root.grid_columnconfigure(0, weight=0, minsize=360)
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self._build_ui()
        self._apply_theme()
        self._load_inputs("Base")
        self.run_calc()
        
        self.root.mainloop()

    def toggle_theme(self):
        self.mode = "Light" if self.mode == "Dark" else "Dark"
        ctk.set_appearance_mode(self.mode)
        self.colors = THEMES[self.mode]
        self._apply_theme()
        self.run_calc()

    def _apply_theme(self):
        c = self.colors
        self.root.configure(fg_color=c["bg"])
        self.sidebar.configure(fg_color=c["panel"])
        self.dashboard.configure(fg_color=c["bg"])
        self._recolor_widget(self.root)
        self.btn_calc.configure(fg_color=c["accent_2"], text_color="#FFFFFF")
        self.scenario_seg.configure(selected_color=c["accent_2"], unselected_color=c["input"], text_color=c["text"])
        self.view_seg.configure(selected_color=c["accent"], unselected_color=c["input"], text_color=c["text"])
        self.chart_frame.configure(fg_color=c["panel"])
        self.matrix_frame.configure(fg_color=c["panel"])
        self.comparison_frame.configure(fg_color=c["panel"])

    def _recolor_widget(self, widget):
        c = self.colors
        try:
            if isinstance(widget, ctk.CTkLabel):
                if "bold" in str(widget.cget("font")).lower():
                    widget.configure(text_color=c["text"])
                else:
                    widget.configure(text_color=c["subtext"])
            if isinstance(widget, ctk.CTkEntry):
                widget.configure(fg_color=c["input"], text_color=c["text"], border_color=c["border"])
            for child in widget.winfo_children():
                self._recolor_widget(child)
        except:
            pass

    def _build_ui(self):
        # Sidebar
        self.sidebar = ctk.CTkFrame(self.root, corner_radius=0, width=360)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        # Header
        header = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(35, 20))
        ctk.CTkLabel(header, text="Valuation", font=("Inter", 24, "bold")).pack(side="left")
        ctk.CTkButton(header, text="☀/☾", width=40, height=25, fg_color="transparent", 
                      border_width=1, command=self.toggle_theme).pack(side="right")

        # Ticker Input & Add Button
        ticker_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        ticker_frame.pack(fill="x", padx=25, pady=(0, 10))
        ctk.CTkLabel(ticker_frame, text="TICKER/COMPANY", font=("Inter", 11, "bold")).pack(anchor="w", pady=(0,5))
        
        ticker_row = ctk.CTkFrame(ticker_frame, fg_color="transparent")
        ticker_row.pack(fill="x")
        self.ticker_entry = ctk.CTkEntry(ticker_row, height=35, font=("Inter", 14, "bold"), 
                                         placeholder_text="Enter ticker")
        self.ticker_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.ticker_entry.insert(0, "ZETA")
        
        ctk.CTkButton(ticker_row, text="+ Add", width=70, height=35, 
                     font=("Inter", 12, "bold"), command=self.add_company).pack(side="right")

        # Company List
        self._build_company_list()

        # Toolbar
        self._build_toolbar()

        # View Mode Toggle
        view_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        view_frame.pack(fill="x", padx=25, pady=(0, 10))
        ctk.CTkLabel(view_frame, text="VIEW MODE", font=("Inter", 11, "bold")).pack(anchor="w", pady=(0,5))
        self.view_seg = ctk.CTkSegmentedButton(view_frame, values=["2D", "3D"], command=self.switch_view)
        self.view_seg.set("2D")
        self.view_seg.pack(fill="x")

        # Scenarios
        self._build_scenarios()

        # Inputs
        self.input_scroll = ctk.CTkScrollableFrame(self.sidebar, fg_color="transparent")
        self.input_scroll.pack(fill="both", expand=True, padx=10, pady=5)

        self._add_group("Company Profile", [("Revenue ($M)", "rev"), ("FCF Margin (%)", "margin"), 
                                             ("Shares (M)", "shares"), ("Price ($)", "price")])
        self._add_group("Capital Structure", [("Cash ($M)", "cash"), ("Debt ($M)", "debt")])
        self._add_group("Projections", [("Growth Y1-5 (%)", "g_high"), ("Terminal Growth (%)", "g_term"), 
                                        ("Target Margin (%)", "margin_target")])
        self._add_group("Valuation Drivers", [("WACC (%)", "wacc"), ("Exit Multiple", "exit_mult"), 
                                              ("Dilution/Yr (%)", "dilution")])

        # Calc Button
        self.btn_calc = ctk.CTkButton(self.sidebar, text="Run Analysis", height=50, 
                                      font=("Inter", 15, "bold"), command=self.run_calc)
        self.btn_calc.pack(fill="x", padx=25, pady=25)

        # Dashboard
        self.dashboard = ctk.CTkFrame(self.root, corner_radius=0)
        self.dashboard.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        self.dashboard.grid_columnconfigure(0, weight=1)
        self.dashboard.grid_rowconfigure(1, weight=1)
        self.dashboard.grid_rowconfigure(2, weight=0)
        self.dashboard.grid_rowconfigure(3, weight=1)

        # KPI Row
        self.kpi_frame = ctk.CTkFrame(self.dashboard, fg_color="transparent")
        self.kpi_frame.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        
        self.lbl_intrinsic = self._add_kpi("Intrinsic Value")
        self.lbl_upside = self._add_kpi("Upside")
        self.lbl_price_target = self._add_kpi("Price Target (5Y)")
        self.lbl_cagr = self._add_kpi("Implied CAGR")

        # Main Chart (2D/3D)
        self.chart_frame = ctk.CTkFrame(self.dashboard, corner_radius=12, height=400)
        self.chart_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 20))
        self.chart_frame.grid_propagate(False)

        # Matrix
        self.matrix_frame = ctk.CTkFrame(self.dashboard, corner_radius=12, height=200)
        self.matrix_frame.grid(row=2, column=0, sticky="ew", pady=(0, 20))

        # Comparison Section
        self.comparison_frame = ctk.CTkFrame(self.dashboard, corner_radius=12)
        self.comparison_frame.grid(row=3, column=0, sticky="nsew")

    def _build_company_list(self):
        list_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        list_frame.pack(fill="x", padx=25, pady=(0, 15))
        
        ctk.CTkLabel(list_frame, text="COMPANIES", font=("Inter", 11, "bold")).pack(anchor="w", pady=(0,5))
        
        self.company_scroll = ctk.CTkScrollableFrame(list_frame, fg_color="transparent", height=100)
        self.company_scroll.pack(fill="x")

    def _build_toolbar(self):
        f = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        f.pack(fill="x", padx=25, pady=(0, 15))
        
        btns = [("💾 Save", self.save_json), ("📂 Load", self.load_json), 
                ("📊 PDF", self.export_comprehensive_pdf)]
        for txt, cmd in btns:
            ctk.CTkButton(f, text=txt, width=80, height=28, font=("Inter", 11), 
                          fg_color="transparent", border_width=1, 
                          command=cmd).pack(side="left", padx=(0, 5))

    def _build_scenarios(self):
        f = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        f.pack(fill="x", padx=25, pady=(0, 10))
        ctk.CTkLabel(f, text="SCENARIO", font=("Inter", 11, "bold")).pack(anchor="w", pady=(0,5))
        self.scenario_seg = ctk.CTkSegmentedButton(f, values=["Bear", "Base", "Bull"], 
                                                   command=self.switch_scenario)
        self.scenario_seg.set("Base")
        self.scenario_seg.pack(fill="x")

    def _add_group(self, title, items):
        f = ctk.CTkFrame(self.input_scroll, fg_color="transparent")
        f.pack(fill="x", pady=10, padx=15)
        ctk.CTkLabel(f, text=title.upper(), font=("Inter", 10, "bold")).pack(anchor="w", pady=(0, 5))
        for lbl, key in items:
            row = ctk.CTkFrame(f, fg_color="transparent", height=32)
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=lbl, font=("Inter", 12)).pack(side="left")
            e = ctk.CTkEntry(row, width=90, height=28, justify="right", font=("Inter", 12))
            e.pack(side="right")
            self.inputs[key] = e

    def _add_kpi(self, title):
        card = ctk.CTkFrame(self.kpi_frame, fg_color="transparent")
        card.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(card, text=title, font=("Inter", 11, "bold")).pack(anchor="w")
        l = ctk.CTkLabel(card, text="---", font=("Inter", 28, "bold"))
        l.pack(anchor="w")
        return l

    def add_company(self):
        """Add current ticker to comparison list"""
        ticker = self.ticker_entry.get().strip().upper()
        if not ticker:
            messagebox.showwarning("Warning", "Please enter a ticker symbol")
            return
        
        if ticker in self.companies:
            messagebox.showinfo("Info", f"{ticker} already added")
            return
        
        if len(self.companies) >= 8:
            messagebox.showwarning("Limit", "Maximum 8 companies for comparison")
            return
        
        # Save current inputs
        try:
            inputs = {k: float(v.get()) for k, v in self.inputs.items()}
            self.run_calc()  # Calculate results
            
            # Store company data
            self.companies[ticker] = {
                'inputs': inputs.copy(),
                'results': self.results.copy(),
                'scenario': self.current_scenario,
                'color': COMPANY_COLORS[len(self.companies) % len(COMPANY_COLORS)]
            }
            
            self._refresh_company_list()
            self._update_comparison()
            
            messagebox.showinfo("Success", f"{ticker} added to comparison!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to add company: {str(e)}")

    def _refresh_company_list(self):
        """Refresh the company list display"""
        for widget in self.company_scroll.winfo_children():
            widget.destroy()
        
        for ticker, data in self.companies.items():
            row = ctk.CTkFrame(self.company_scroll, fg_color="transparent")
            row.pack(fill="x", pady=2)
            
            # Color indicator
            color_box = ctk.CTkFrame(row, fg_color=data['color'], width=4, height=25)
            color_box.pack(side="left", padx=(0, 8))
            
            # Ticker label
            ctk.CTkLabel(row, text=ticker, font=("Inter", 12, "bold")).pack(side="left")
            
            # Upside indicator
            upside = data['results']['upside']
            upside_text = f"{upside:+.1%}"
            upside_color = self.colors["accent"] if upside > 0 else "#FF4500"
            ctk.CTkLabel(row, text=upside_text, font=("Inter", 11), 
                        text_color=upside_color).pack(side="left", padx=(10, 0))
            
            # Remove button
            ctk.CTkButton(row, text="✕", width=30, height=25, 
                         fg_color="transparent", hover_color="#FF4500",
                         command=lambda t=ticker: self.remove_company(t)).pack(side="right")
            
            # Load button
            ctk.CTkButton(row, text="↻", width=30, height=25,
                         fg_color="transparent",
                         command=lambda t=ticker: self.load_company(t)).pack(side="right", padx=(0, 5))

    def remove_company(self, ticker):
        """Remove company from comparison"""
        if ticker in self.companies:
            del self.companies[ticker]
            self._refresh_company_list()
            self._update_comparison()

    def load_company(self, ticker):
        """Load company data into inputs"""
        if ticker in self.companies:
            data = self.companies[ticker]
            self.ticker_entry.delete(0, 'end')
            self.ticker_entry.insert(0, ticker)
            self.ticker = ticker
            
            # Load inputs
            for key, value in data['inputs'].items():
                if key in self.inputs:
                    self.inputs[key].delete(0, 'end')
                    self.inputs[key].insert(0, str(value))
            
            self.run_calc()

    def switch_view(self, mode):
        """Toggle between 2D and 3D views"""
        self.view_mode = mode
        self.run_calc()

    def _get_default_data(self):
        base = {"rev": "1700", "margin": "12", "shares": "240", "price": "20", "cash": "600", "debt": "200", 
                "g_high": "18", "g_term": "3", "margin_target": "25", "wacc": "10", "exit_mult": "25", "dilution": "2"}
        return {"Bear": {**base, "g_high": "6", "wacc": "11"}, 
                "Base": base, 
                "Bull": {**base, "g_high": "18", "wacc": "8"}}

    def switch_scenario(self, mode):
        curr = {k: v.get() for k, v in self.inputs.items()}
        self.scenario_data[self.current_scenario] = curr
        self.current_scenario = mode
        self._load_inputs(mode)
        self.run_calc()

    def _load_inputs(self, mode):
        d = self.scenario_data[mode]
        for k, v in self.inputs.items():
            if k in d:
                v.delete(0, 'end')
                v.insert(0, str(d[k]))

    def run_calc(self):
        try:
            d = {k: float(v.get()) for k, v in self.inputs.items()}
            self.ticker = self.ticker_entry.get().strip().upper() or "COMPANY"
            
            # Store for export
            self.last_calc = d.copy()
            
            projections = []
            curr_rev = d['rev']
            pv_sum = 0
            
            for i in range(1, 11):
                if i <= 5: g = d['g_high']/100
                else: g = (d['g_high']/100) - (((d['g_high']-d['g_term'])/100)/5)*(i-5)
                
                curr_rev *= (1+g)
                m = (d['margin'] + ((d['margin_target']-d['margin'])/10)*i)/100
                fcf = curr_rev * m
                disc = (1 + d['wacc']/100) ** (i - 0.5)
                pv = fcf / disc
                pv_sum += pv
                projections.append({"year": i, "rev": curr_rev, "fcf": fcf, "pv": pv})

            final_fcf = projections[-1]['fcf']
            term_val = final_fcf * d['exit_mult']
            pv_term = term_val / ((1 + d['wacc']/100) ** 10)
            
            ent_val = pv_sum + pv_term
            eq_val = ent_val + d['cash'] - d['debt']
            final_shares = d['shares'] * ((1 + d['dilution']/100)**10)
            intrinsic = eq_val / final_shares
            
            upside = (intrinsic - d['price']) / d['price']
            target_price = (final_fcf * d['exit_mult']) / final_shares
            cagr = (target_price / d['price']) ** (1/10) - 1

            # Store results
            self.results = {
                'intrinsic': intrinsic,
                'upside': upside,
                'target_price': target_price,
                'cagr': cagr,
                'projections': projections
            }

            # Update Display
            self.lbl_intrinsic.configure(text=f"${intrinsic:,.2f}")
            self.lbl_price_target.configure(text=f"${target_price:,.2f}")
            u_col = self.colors["accent"] if upside > 0 else "#FF4500"
            self.lbl_upside.configure(text=f"{upside:+.1%}", text_color=u_col)
            self.lbl_cagr.configure(text=f"{cagr:.1%}")

            # Render based on view mode
            if self.view_mode == "3D":
                self._render_3d_chart(projections)
            else:
                self._render_2d_chart(projections)
            
            self._render_matrix(intrinsic, d['wacc'], d['exit_mult'], d['price'])

        except Exception as e:
            print(f"Calculation error: {e}")

    def _render_2d_chart(self, projections):
        """Default 2D chart view"""
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
        
        c = self.colors
        fig, ax1 = plt.subplots(figsize=(10, 4.5), dpi=100)
        fig.patch.set_facecolor(c["panel"])
        ax1.set_facecolor(c["panel"])
        
        years = range(1, 11)
        revs = [p['rev'] for p in projections]
        fcfs = [p['fcf'] for p in projections]
        
        # Dual Axis
        ax1.bar(years, fcfs, color=c["accent_2"], alpha=0.8, label="FCF", width=0.6)
        ax2 = ax1.twinx()
        ax2.plot(years, revs, color=c["accent"], linewidth=3, marker='o', 
                markersize=8, label="Revenue", markerfacecolor=c["accent"], 
                markeredgewidth=2, markeredgecolor='white')
        
        # Styling
        ax1.set_xlabel("Year", color=c["text"], fontsize=11, fontweight="bold")
        ax1.set_ylabel("Free Cash Flow ($M)", color=c["accent_2"], fontsize=10, fontweight="bold")
        ax2.set_ylabel("Revenue ($M)", color=c["accent"], fontsize=10, fontweight="bold")
        ax1.set_title(f"{self.ticker} - 10 Year Projection", color=c["text"], 
                      fontsize=14, fontweight="bold", pad=15)
        
        ax1.tick_params(axis='x', colors=c["text"])
        ax1.tick_params(axis='y', colors=c["text"])
        ax2.tick_params(axis='y', colors=c["text"])
        
        for ax in [ax1, ax2]:
            ax.spines['top'].set_visible(False)
            ax.spines['bottom'].set_color(c["border"])
            ax.spines['left'].set_visible(False)
            ax.spines['right'].set_visible(False)
        
        ax1.grid(axis='y', color=c["border"], linestyle='--', alpha=0.3)
        
        # Combined legend
        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', 
                  framealpha=0.9, fontsize=10)
        
        plt.tight_layout()
        self.canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
        
        self.current_fig = fig

    def _render_3d_chart(self, projections):
        """Interactive 3D chart with mouse rotation"""
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
        
        c = self.colors
        fig = plt.figure(figsize=(10, 4.5), dpi=100)
        fig.patch.set_facecolor(c["panel"])
        
        ax = fig.add_subplot(111, projection='3d')
        ax.set_facecolor(c["panel"])
        
        years = np.array([p['year'] for p in projections])
        revs = np.array([p['rev'] for p in projections])
        fcfs = np.array([p['fcf'] for p in projections])
        pvs = np.array([p['pv'] for p in projections])
        
        # FCF bars in 3D
        for i, (year, fcf) in enumerate(zip(years, fcfs)):
            ax.bar3d(year-0.4, 0, 0, 0.35, 1, fcf, 
                    color=c["accent_2"], alpha=0.8, zsort='average')
        
        # PV line
        ax.plot(years, np.ones_like(years)*2, pvs, 
                color=c["accent"], linewidth=3, marker='o', 
                markersize=7, label="Present Value", zorder=100)
        
        # Revenue trend line
        ax.plot(years, np.zeros_like(years), revs, 
                color='#FFD700', linewidth=2.5, marker='s', 
                markersize=6, label="Revenue", zorder=100)
        
        # Styling
        ax.set_xlabel('Year', color=c["text"], fontsize=10, fontweight='bold', labelpad=10)
        ax.set_ylabel('Metric', color=c["text"], fontsize=10, fontweight='bold', labelpad=10)
        ax.set_zlabel('Value ($M)', color=c["text"], fontsize=10, fontweight='bold', labelpad=10)
        ax.set_title(f"{self.ticker} - 3D Analysis", color=c["text"], 
                    fontsize=14, fontweight="bold", pad=15)
        
        ax.tick_params(colors=c["text"], labelsize=8)
        ax.xaxis.pane.fill = False
        ax.yaxis.pane.fill = False
        ax.zaxis.pane.fill = False
        
        # Set background color for panes
        ax.xaxis.pane.set_edgecolor(c["border"])
        ax.yaxis.pane.set_edgecolor(c["border"])
        ax.zaxis.pane.set_edgecolor(c["border"])
        
        ax.grid(True, alpha=0.2, color=c["border"])
        
        # Set initial view (no auto-rotation)
        ax.view_init(elev=25, azim=45)
        
        ax.legend(loc='upper left', framealpha=0.9, fontsize=9)
        
        plt.tight_layout()
        self.canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
        
        self.current_fig = fig

    def _render_matrix(self, base_val, base_wacc, base_mult, price):
        for w in self.matrix_frame.winfo_children():
            w.destroy()
        
        c = self.colors
        grid = ctk.CTkFrame(self.matrix_frame, fg_color="transparent")
        grid.pack(expand=True, pady=10)
        
        ctk.CTkLabel(grid, text="Sensitivity Analysis: WACC vs Exit Multiple", 
                    font=("Inter", 11, "bold"), text_color=c["text"]).grid(
                    row=0, column=0, columnspan=4, pady=(0, 8))
        
        ctk.CTkLabel(grid, text="WACC\\Exit", font=("Inter", 9), 
                    text_color=c["subtext"]).grid(row=1, column=0, padx=8)
        
        mults = [base_mult-2, base_mult, base_mult+2]
        waccs = [base_wacc-1, base_wacc, base_wacc+1]
        
        for i, m in enumerate(mults):
            ctk.CTkLabel(grid, text=f"{m}x", font=("Inter", 10, "bold"), 
                        text_color=c["text"]).grid(row=1, column=i+1, padx=3)
            
        for r, w in enumerate(waccs):
            ctk.CTkLabel(grid, text=f"{w}%", font=("Inter", 10, "bold"), 
                        text_color=c["text"]).grid(row=r+2, column=0, padx=8)
            
            for col, m in enumerate(mults):
                adj_val = base_val * (1 + (base_wacc-w)*0.15) * (1 + (m-base_mult)*0.04)
                diff = (adj_val - price) / price
                
                if diff > 0.15: bg = c["accent"]
                elif diff > 0: bg = "#2D4F44" if self.mode=="Dark" else "#C8E6C9"
                elif diff > -0.15: bg = "#4F2D2D" if self.mode=="Dark" else "#FFCDD2"
                else: bg = "#FF4500"
                
                box = ctk.CTkFrame(grid, fg_color=bg, width=85, height=38)
                box.grid(row=r+2, column=col+1, padx=3, pady=3)
                box.grid_propagate(False)
                
                txt_col = "#FFFFFF" if self.mode=="Dark" or abs(diff) > 0.15 else "#000000"
                ctk.CTkLabel(box, text=f"${adj_val:.0f}\n{diff:+.1%}", 
                           text_color=txt_col, font=("Inter", 9, "bold")).place(
                           relx=0.5, rely=0.5, anchor="center")

    def _update_comparison(self):
        """Render comparison chart for multiple companies"""
        # Clear previous comparison
        for widget in self.comparison_frame.winfo_children():
            widget.destroy()

        if not self.companies:
            return

        c = self.colors
        
        # Prepare data
        tickers = list(self.companies.keys())
        upsides = [self.companies[t]['results']['upside'] for t in tickers]
        colors = [self.companies[t]['color'] for t in tickers]

        # Create Figure
        fig, ax = plt.subplots(figsize=(10, 3), dpi=100)
        fig.patch.set_facecolor(c["panel"])
        ax.set_facecolor(c["panel"])

        # Plot Bars
        bars = ax.bar(tickers, upsides, color=colors, alpha=0.9)

        # Add value labels
        for bar in bars:
            height = bar.get_height()
            offset = 0.05 if height >= 0 else -0.15
            ax.text(bar.get_x() + bar.get_width()/2., height + offset,
                    f'{height:+.1%}',
                    ha='center', va='bottom', color=c["text"], fontweight="bold", fontsize=9)

        # Styling
        ax.set_title("Peer Comparison: Upside Potential", color=c["text"], 
                    fontsize=12, fontweight="bold", pad=10)
        ax.axhline(0, color=c["text"], linewidth=0.8, alpha=0.5)
        ax.tick_params(colors=c["text"])
        
        for spine in ax.spines.values():
            spine.set_visible(False)

        plt.tight_layout()

        # Embed in Frame
        canvas = FigureCanvasTkAgg(fig, master=self.comparison_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

    def save_json(self):
        try:
            file_path = filedialog.asksaveasfilename(defaultextension=".json",
                                                   filetypes=[("JSON files", "*.json")])
            if not file_path: return
            
            data = {
                "inputs": {k: v.get() for k, v in self.inputs.items()},
                "ticker": self.ticker,
                "companies": self.companies
            }
            
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=4)
            messagebox.showinfo("Success", "Analysis saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def load_json(self):
        try:
            file_path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
            if not file_path: return

            with open(file_path, 'r') as f:
                data = json.load(f)

            # Load basic inputs
            if "inputs" in data:
                for k, v in data["inputs"].items():
                    if k in self.inputs:
                        self.inputs[k].delete(0, 'end')
                        self.inputs[k].insert(0, str(v))
            
            # Load ticker
            if "ticker" in data:
                self.ticker_entry.delete(0, 'end')
                self.ticker_entry.insert(0, data["ticker"])

            # Load companies comparison
            if "companies" in data:
                self.companies = data["companies"]
                self._refresh_company_list()
                self._update_comparison()

            self.run_calc()
            messagebox.showinfo("Success", "Analysis loaded!")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def export_comprehensive_pdf(self):
        try:
            file_path = filedialog.asksaveasfilename(defaultextension=".pdf",
                                                   filetypes=[("PDF files", "*.pdf")])
            if not file_path: return

            with PdfPages(file_path) as pdf:
                # Page 1: Main Chart
                pdf.savefig(self.current_fig, bbox_inches='tight')
                
            messagebox.showinfo("Success", "PDF Export successful!")
        except Exception as e:
            messagebox.showerror("Error", str(e))

if __name__ == "__main__":
    app = DesignDCF()