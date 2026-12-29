//+------------------------------------------------------------------+
//|                                               SniperFeedWeb.mq5  |
//| Mengirim candle tertutup ke aplikasi Sniper XAU Desk lewat HTTPS. |
//| HANYA MEMBACA HARGA: tidak ada fungsi order.                     |
//| Syarat: Tools > Options > Expert Advisors > centang              |
//| "Allow WebRequest for listed URL" dan tambahkan alamat server.   |
//+------------------------------------------------------------------+
#property copyright   "Sniper XAU Desk"
#property version     "1.14"
#property description "Pengirim harga untuk Sniper XAU Desk. Tidak pernah menempatkan order."

input string InpUrl      = "https://trade.deluwang.my.id/api/feed"; // alamat penerima di server
input string InpToken    = "";       // kunci rahasia (sama dengan FEED_TOKEN di server)
input int    InpSeconds  = 10;       // jeda kirim (detik)
input string InpGold     = "GOLDi";  // simbol emas (sama dengan data backtest)
input int    InpHistDays = 90;       // riwayat M1 emas yang dikirim saat EA mulai (hari)
input string InpFxFrom   = "2025.07.01"; // riwayat M1 valas dikirim mulai tanggal ini (sekali, lalu lanjut terus)

string Bases[] = {"XAUUSD", "XAGUSD", "EURUSD", "USDJPY", "GBPUSD", "USDCAD", "USDSEK", "USDCHF"};
string Names[];
bool   HistDone = false;
// valas M1 (untuk uji sinyal & tampilan Valas di aplikasi); riwayat Max bars in chart di MT5 harus cukup (Unlimited)
string FxBases[] = {"EURUSD", "EURJPY", "USDJPY", "AUDJPY", "GBPUSD", "GBPJPY", "EURGBP"};
string FxNames[];
int    FxWait[];                               // berapa putaran sebuah pair menunggu riwayat MT5 selesai diunduh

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

long ServerOffset()
  {
   long d = (long)(TimeTradeServer() - TimeGMT());
   return (long)MathRound(d / 1800.0) * 1800;
  }

// candle tertutup -> "[[t,o,h,l,c,v,biaya],...]" (t = detik UTC)
string RatesJson(const string sym, ENUM_TIMEFRAMES tf, int start, int count, long off)
  {
   MqlRates r[];
   int n = CopyRates(sym, tf, start, count, r);
   if(n <= 0)
      return "[]";
   return ToJson(r, n, SymbolInfoDouble(sym, SYMBOL_POINT), off);
  }

string ToJson(MqlRates &r[], int n, double pt, long off)
  {
   string s = "[";
   for(int i = 0; i < n; i++)
     {
      if(i > 0)
         s += ",";
      s += StringFormat("[%I64d,%.5f,%.5f,%.5f,%.5f,%I64d,%.5f]", (long)r[i].time - off, r[i].open, r[i].high, r[i].low, r[i].close,
                        r[i].tick_volume, r[i].spread * pt);
     }
   return s + "]";
  }

bool Post(const string json)
  {
   char data[], res[];
   string rh;
   StringToCharArray(json, data, 0, StringLen(json), CP_UTF8);
   string headers = "Content-Type: application/json\r\nX-Feed-Token: " + InpToken + "\r\n";
   ResetLastError();
   int code = WebRequest("POST", InpUrl, headers, 20000, data, res, rh);
   if(code != 200)
     {
      Print("SniperFeedWeb: kirim gagal, kode ", code, " error ", GetLastError(),
            code == -1 ? " (tambahkan alamat di Tools > Options > Expert Advisors > Allow WebRequest)" : "");
      return false;
     }
   return true;
  }

int OnInit()
  {
   if(InpToken == "")
     {
      Print("SniperFeedWeb: isi InpToken dulu");
      return(INIT_PARAMETERS_INCORRECT);
     }
   ArrayResize(Names, ArraySize(Bases));
   for(int i = 0; i < ArraySize(Names); i++)
      Names[i] = "";                             // isi baru ArrayResize = NULL (bukan ""), dan NULL dibaca MT5 sebagai simbol chart
   ArrayResize(FxNames, ArraySize(FxBases));
   ArrayResize(FxWait, ArraySize(FxBases));
   for(int i = 0; i < ArraySize(FxNames); i++)
     {
      FxNames[i] = "";
      FxWait[i] = 0;
     }
   EventSetTimer(InpSeconds);
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
  }

void OnTimer()
  {
   if(Names[0] == "" && SymbolSelect(InpGold, true))
     {
      Names[0] = InpGold;
      Comment("");
     }
   // emas hanya dari simbol akun bot (InpGold), tidak dicari ke simbol mirip: MT5 yang login ke akun/broker lain
   // (mis. XAUUSDc) tidak boleh menimpa harga bot di server
   if(Names[0] == "")
     {
      Comment("SniperFeedWeb: simbol ", InpGold, " tidak ada di akun ini (MT5 login ke akun lain?). Harga TIDAK dikirim.");
      return;
     }
   for(int i = 1; i < ArraySize(Bases); i++)
      if(Names[i] == "")
         Names[i] = FindSymbol(Bases[i]);
   long off = ServerOffset();
   // riwayat sekali saat mulai, dipotong 5000 candle per kiriman
   if(!HistDone)
     {
      string list = "";
      for(int i = 0; i < ArraySize(Bases); i++)
         list += " " + Bases[i] + "=" + (Names[i] == "" ? "-" : Names[i]);
      Print("SniperFeedWeb: simbol", list);
      int total = InpHistDays * 1440;
      bool ok = true;
      for(int start = total; start > 200 && ok; start -= 5000)
         ok = Post("{\"gold\":" + RatesJson(Names[0], PERIOD_M1, start - 5000 + 1 > 1 ? start - 5000 + 1 : 1, 5000, off) + "}");
      string oh = "";
      for(int i = 1; i < ArraySize(Bases); i++)
         if(Names[i] != "")
           {
            if(oh != "")
               oh += ",";
            oh += "\"" + Bases[i] + "\":" + RatesJson(Names[i], PERIOD_H1, 1, 2000, off);   // H1 untuk SMT dan antarpasar
           }
      if(ok && oh != "")
         ok = Post("{\"others\":{" + oh + "}}");
      HistDone = ok;
     }
   string others = "";
   for(int i = 1; i < ArraySize(Bases); i++)
      if(Names[i] != "")
        {
         if(others != "")
            others += ",";
         others += "\"" + Bases[i] + "\":" + RatesJson(Names[i], PERIOD_H1, 1, 3, off);
        }
   string status = StringFormat("{\"connected\":%s,\"server\":\"%s\",\"gold\":\"%s\",\"offset\":%I64d,\"utc\":%I64d}",
                                TerminalInfoInteger(TERMINAL_CONNECTED) ? "true" : "false", AccountInfoString(ACCOUNT_SERVER),
                                Names[0], off, (long)TimeGMT());
   Post("{\"gold\":" + RatesJson(Names[0], PERIOD_M1, 1, 200, off) + ",\"others\":{" + others + "},\"status\":" + status + "}");
   SendFx(off);
  }

// candle M1 valas sejak penunjuk terakhir yang sudah terkirim (variabel global terminal "SniperFeedFx2_<pair>", tahan restart;
// hapus lewat F3 untuk kirim ulang), paling banyak 1 hari per pair per putaran: riwayat sejak InpFxFrom terkejar sedikit demi
// sedikit tanpa menahan kiriman emas, lalu tiap putaran hanya candle baru. Penunjuk hanya maju bila riwayat MT5 untuk rentang itu
// sudah ada; bila MT5 tidak punya riwayat sejauh itu (Max bars in chart terlalu kecil), sesudah ±5 menit menunggu penunjuk
// melompat ke candle tertua yang ada dan EA menulis peringatan.
void SendFx(long off)
  {
   datetime from0 = StringToTime(InpFxFrom);
   for(int i = 0; i < ArraySize(FxBases); i++)
     {
      if(FxNames[i] == "")
         FxNames[i] = FindSymbol(FxBases[i]);
      if(FxNames[i] == "")
         continue;
      string sym = FxNames[i], gv = "SniperFeedFx2_" + FxBases[i];
      datetime p = GlobalVariableCheck(gv) ? (datetime)GlobalVariableGet(gv) : from0 - 60;
      datetime last = iTime(sym, PERIOD_M1, 1);                     // candle tertutup terakhir
      if(last <= 0 || p >= last)
         continue;
      datetime to = p + 86400 < last ? p + 86400 : last;
      MqlRates r[];
      int n = CopyRates(sym, PERIOD_M1, p + 60, to, r);              // juga memicu MT5 mengunduh riwayat yang belum ada
      datetime first = (datetime)SeriesInfoInteger(sym, PERIOD_M1, SERIES_FIRSTDATE);
      bool ready = n >= 0 && SeriesInfoInteger(sym, PERIOD_M1, SERIES_SYNCHRONIZED) && first > 0 && first <= p + 60;
      if(!ready)
        {
         if(++FxWait[i] < 30)
            continue;                                                 // riwayat belum siap: coba lagi putaran berikutnya
         if(first > p + 60)
           {
            Print("SniperFeedWeb: riwayat M1 ", sym, " di MT5 hanya ada sejak ", TimeToString(first),
                  " (Tools > Options > Charts > Max bars in chart = Unlimited lalu restart MT5 untuk riwayat lebih panjang)");
            GlobalVariableSet(gv, (double)(first - 60));
           }
         FxWait[i] = 0;
         continue;
        }
      FxWait[i] = 0;
      // hanya candle di dalam rentang yang diminta
      MqlRates k[];
      int m = 0;
      ArrayResize(k, n);
      for(int j = 0; j < n; j++)
         if(r[j].time > p && r[j].time <= to)
            k[m++] = r[j];
      if(m > 0 && !Post("{\"fx\":{\"" + FxBases[i] + "\":" + ToJson(k, m, SymbolInfoDouble(sym, SYMBOL_POINT), off) + "}}"))
         return;
      GlobalVariableSet(gv, (double)to);
     }
  }

//+------------------------------------------------------------------+
