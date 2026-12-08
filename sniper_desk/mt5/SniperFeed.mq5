//+------------------------------------------------------------------+
//|                                                  SniperFeed.mq5  |
//| Menulis candle tertutup ke folder MQL5\Files\feed untuk aplikasi |
//| Sniper XAU Desk. HANYA MEMBACA HARGA: tidak ada fungsi order.    |
//+------------------------------------------------------------------+
#property copyright   "Sniper XAU Desk"
#property version     "1.00"
#property description "Pembaca harga untuk Sniper XAU Desk. Tidak pernah menempatkan order."

input int InpGoldBars   = 3000;    // candle M1 emas yang ditulis tiap putaran
input int InpGoldHist   = 100000;  // candle M1 emas untuk riwayat (ditulis saat mulai dan tiap jam)
input int InpOtherBars  = 2000;    // candle H1 pasar lain
input int InpSeconds    = 5;       // jeda tulis (detik)

string Bases[] = {"XAUUSD", "XAGUSD", "EURUSD", "USDJPY", "GBPUSD", "USDCAD", "USDSEK", "USDCHF"};
string Names[];
datetime LastHist = 0;

// Cari nama simbol broker yang diawali nama dasar (contoh XAUUSD, XAUUSD., XAUUSDm)
string FindSymbol(const string base)
  {
   if(SymbolSelect(base, true))
      return base;
   int total = SymbolsTotal(false);
   for(int i = 0; i < total; i++)
     {
      string s = SymbolName(i, false);
      if(StringFind(s, base) == 0 && SymbolSelect(s, true))
         return s;
     }
   return "";
  }

int OnInit()
  {
   ArrayResize(Names, ArraySize(Bases));
   for(int i = 0; i < ArraySize(Bases); i++)
      Names[i] = FindSymbol(Bases[i]);
   EventSetTimer(InpSeconds);
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
  }

// Selisih jam server broker terhadap UTC, dibulatkan ke 30 menit
long ServerOffset()
  {
   long d = (long)(TimeTradeServer() - TimeGMT());
   return (long)MathRound(d / 1800.0) * 1800;
  }

bool WriteRates(const string sym, const string file, ENUM_TIMEFRAMES tf, int count, long offset)
  {
   MqlRates r[];
   int n = CopyRates(sym, tf, 1, count, r);          // mulai dari 1 = hanya candle yang sudah tutup
   if(n <= 0)
      return false;
   double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
   string tmp = "feed\\" + file + ".tmp";
   int h = FileOpen(tmp, FILE_WRITE | FILE_CSV | FILE_ANSI, ',');
   if(h == INVALID_HANDLE)
      return false;
   for(int i = 0; i < n; i++)
      FileWrite(h, (long)r[i].time - offset, DoubleToString(r[i].open, 5), DoubleToString(r[i].high, 5), DoubleToString(r[i].low, 5),
                DoubleToString(r[i].close, 5), r[i].tick_volume, DoubleToString(r[i].spread * pt, 5));
   FileClose(h);
   return FileMove(tmp, 0, "feed\\" + file + ".csv", FILE_REWRITE);
  }

void OnTimer()
  {
   long off = ServerOffset();
   for(int i = 0; i < ArraySize(Bases); i++)
      if(Names[i] == "")
         Names[i] = FindSymbol(Bases[i]);      // daftar simbol baru terisi sesudah login
   if(Names[0] != "")
     {
      WriteRates(Names[0], "XAUUSD_M1", PERIOD_M1, InpGoldBars, off);
      if(TimeCurrent() - LastHist > 3600)
        {
         if(WriteRates(Names[0], "XAUUSD_M1_hist", PERIOD_M1, InpGoldHist, off))
            LastHist = TimeCurrent();
        }
     }
   for(int i = 1; i < ArraySize(Bases); i++)
      if(Names[i] != "")
         WriteRates(Names[i], Bases[i] + "_H1", PERIOD_H1, InpOtherBars, off);
   int h = FileOpen("feed\\status.tmp", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h != INVALID_HANDLE)
     {
      FileWriteString(h, StringFormat("{\"connected\": %s, \"server\": \"%s\", \"gold\": \"%s\", \"offset\": %d, \"utc\": %d}",
                                      TerminalInfoInteger(TERMINAL_CONNECTED) ? "true" : "false", AccountInfoString(ACCOUNT_SERVER),
                                      Names[0], off, (long)TimeGMT()));
      FileClose(h);
      FileMove("feed\\status.tmp", 0, "feed\\status.json", FILE_REWRITE);
     }
  }
//+------------------------------------------------------------------+
