//+------------------------------------------------------------------+
//|                                                 SniperOrder.mq5  |
//| Order otomatis Sniper XAU Desk: tiap beberapa detik bertanya ke  |
//| server, membuka posisi 0,01 lot dengan SL/TP terpasang di broker, |
//| menutup posisi saat waktunya habis, dan melapor hasilnya.        |
//| Syarat: Tools > Options > Expert Advisors > centang              |
//| "Allow WebRequest for listed URL" berisi alamat server, dan      |
//| tombol Algo Trading menyala.                                     |
//+------------------------------------------------------------------+
#property copyright   "Sniper XAU Desk"
#property version     "1.02"
#property description "Order otomatis Sniper XAU Desk (0,01 lot per sinyal)."

#include <Trade/Trade.mqh>

input string InpUrl     = "https://trade.deluwang.my.id/api/ea/"; // alamat server (akhiri dengan /)
input string InpToken   = "";        // kunci rahasia (sama dengan FEED_TOKEN di server)
input string InpSymbol  = "GOLDi";   // simbol emas
input int    InpSeconds = 3;         // jeda tanya ke server (detik)
input long   InpMagic   = 261212;    // penanda posisi milik EA ini
input int    InpSlip    = 100;       // selip harga maksimum (point)

CTrade Trade;
long   Done[];                       // id order yang sudah diproses sejak EA dipasang

bool Http(const string path, const string json, string &out)
  {
   char data[], res[];
   string rh;
   StringToCharArray(json, data, 0, StringLen(json), CP_UTF8);
   string headers = "Content-Type: application/json\r\nX-Feed-Token: " + InpToken + "\r\n";
   ResetLastError();
   int code = WebRequest("POST", InpUrl + path, headers, 15000, data, res, rh);
   if(code != 200)
     {
      Print("SniperOrder: ", path, " gagal, kode ", code, " error ", GetLastError(),
            code == -1 ? " (tambahkan alamat di Tools > Options > Expert Advisors > Allow WebRequest)" : "");
      return false;
     }
   out = CharArrayToString(res, 0, WHOLE_ARRAY, CP_UTF8);
   return true;
  }

// nilai 0,01 lot untuk gerak emas $1, dalam mata uang akun
double ValuePerDollar()
  {
   double tv = SymbolInfoDouble(InpSymbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(InpSymbol, SYMBOL_TRADE_TICK_SIZE);
   return ts > 0 ? tv / ts * 0.01 : 0;
  }

// batas aman: paling banyak 1 sen (0,01 dolar) per $1 gerak emas
bool SizeOk()
  {
   double v = ValuePerDollar();
   string cur = AccountInfoString(ACCOUNT_CURRENCY);
   StringToUpper(cur);
   double usd = (StringFind(cur, "USC") == 0 || cur == "CNT") ? v / 100.0 : v;   // akun cent: USC / CNT
   bool hedging = AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
   return v > 0 && usd <= 0.0101 && hedging;
  }

bool TradeAllowed()
  {
   return TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED);
  }

int CountMine()
  {
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetTicket(i) > 0 && PositionGetInteger(POSITION_MAGIC) == InpMagic)
         n++;
   return n;
  }

bool IsDone(const long id)
  {
   for(int i = 0; i < ArraySize(Done); i++)
      if(Done[i] == id)
         return true;
   return false;
  }

void MarkDone(const long id)
  {
   int n = ArraySize(Done);
   ArrayResize(Done, n + 1);
   Done[n] = id;
  }

// posisi milik order id (cari lewat komentar "SXD<id>"); 0 bila tidak ada
ulong FindPosition(const string cmt)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t > 0 && PositionGetInteger(POSITION_MAGIC) == InpMagic && PositionGetString(POSITION_COMMENT) == cmt)
         return t;
     }
   return 0;
  }

// order ini pernah dibuka (30 hari terakhir)? cegah order dobel bila laporan sebelumnya gagal terkirim
bool OpenedBefore(const string cmt)
  {
   if(!HistorySelect(TimeCurrent() - 30 * 86400, TimeCurrent() + 86400))
      return false;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
     {
      ulong d = HistoryDealGetTicket(i);
      if(d > 0 && HistoryDealGetInteger(d, DEAL_MAGIC) == InpMagic && HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN
         && HistoryDealGetString(d, DEAL_COMMENT) == cmt)
         return true;
     }
   return false;
  }

void Report(const string json)
  {
   string out;
   Http("report", json, out);
  }

void ReportOpened(const long id, const ulong ticket)
  {
   if(!PositionSelectByTicket(ticket))
      return;
   Report(StringFormat("{\"id\":%I64d,\"event\":\"opened\",\"ticket\":%I64u,\"price\":%.2f,\"time\":%I64d}", id, ticket,
                       PositionGetDouble(POSITION_PRICE_OPEN), (long)PositionGetInteger(POSITION_TIME) - (long)(TimeTradeServer() - TimeGMT())));
  }

void ReportSkip(const long id, const string ev, const string msg)
  {
   Report(StringFormat("{\"id\":%I64d,\"event\":\"%s\",\"msg\":\"%s\"}", id, ev, msg));
  }

void DoOpen(string &f[])
  {
   long   id     = StringToInteger(f[1]);
   int    side   = (int)StringToInteger(f[2]);
   double sl     = StringToDouble(f[3]);
   double tp     = StringToDouble(f[4]);
   double maxpx  = StringToDouble(f[5]);
   long   valid  = StringToInteger(f[6]);
   string cmt    = "SXD" + IntegerToString(id);
   ulong have = FindPosition(cmt);
   if(have > 0)
     {
      ReportOpened(id, have);                    // server masih menganggap baru: laporan sebelumnya belum sampai
      if(!IsDone(id))
         MarkDone(id);
      return;
     }
   if(IsDone(id))
      return;
   if(OpenedBefore(cmt))
     {
      ReportSkip(id, "fail", "order ini sudah pernah dibuka sebelumnya");
      MarkDone(id);
      return;
     }
   if(!TradeAllowed() || !SizeOk())
      return;                                    // tunggu: server menandai "dilewati" bila lewat batas telat
   if((long)TimeGMT() > valid)
     {
      ReportSkip(id, "skip", "lewat batas telat masuk");
      MarkDone(id);
      return;
     }
   double price = side > 0 ? SymbolInfoDouble(InpSymbol, SYMBOL_ASK) : SymbolInfoDouble(InpSymbol, SYMBOL_BID);
   if(price <= 0)
      return;
   if(maxpx > 0 && side * (price - maxpx) > 0)
     {
      ReportSkip(id, "skip", "harga " + DoubleToString(price, 2) + " sudah lewat batas telat " + DoubleToString(maxpx, 2));
      MarkDone(id);
      return;
     }
   if(side * (price - sl) <= 0 || (tp > 0 && side * (tp - price) <= 0))
     {
      ReportSkip(id, "skip", "harga " + DoubleToString(price, 2) + " sudah melewati SL/TP");
      MarkDone(id);
      return;
     }
   int dg = (int)SymbolInfoInteger(InpSymbol, SYMBOL_DIGITS);
   sl = NormalizeDouble(sl, dg);
   tp = tp > 0 ? NormalizeDouble(tp, dg) : 0;
   bool ok = side > 0 ? Trade.Buy(0.01, InpSymbol, 0, sl, tp, cmt) : Trade.Sell(0.01, InpSymbol, 0, sl, tp, cmt);
   uint rc = Trade.ResultRetcode();
   MarkDone(id);
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED))
     {
      Sleep(500);
      ulong t = FindPosition(cmt);
      if(t > 0)
         ReportOpened(id, t);
      else
         Done[ArraySize(Done) - 1] = -1;         // posisi belum terlihat: cek ulang di putaran berikutnya
      return;
     }
   ReportSkip(id, "fail", "broker menolak: " + IntegerToString(rc) + " " + Trade.ResultRetcodeDescription());
  }

string ReasonName(const long r)
  {
   if(r == DEAL_REASON_SL)
      return "SL";
   if(r == DEAL_REASON_TP)
      return "TP";
   if(r == DEAL_REASON_EXPERT)
      return "EA";
   if(r == DEAL_REASON_SO)
      return "stop out";
   return "manual";
  }

// posisi sudah tertutup -> laporkan harga keluar dan hasil bersih (untung + swap + komisi)
void ReportClosed(const long id, const ulong ticket)
  {
   if(!HistorySelectByPosition(ticket))
      return;
   double profit = 0, price = 0;
   long   t = 0, reason = -1;
   for(int i = 0; i < HistoryDealsTotal(); i++)
     {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0)
         continue;
      profit += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
      long en = HistoryDealGetInteger(d, DEAL_ENTRY);
      if(en == DEAL_ENTRY_OUT || en == DEAL_ENTRY_OUT_BY)
        {
         price  = HistoryDealGetDouble(d, DEAL_PRICE);
         t      = (long)HistoryDealGetInteger(d, DEAL_TIME) - (long)(TimeTradeServer() - TimeGMT());
         reason = HistoryDealGetInteger(d, DEAL_REASON);
        }
     }
   if(reason < 0)
      return;                                    // riwayat belum lengkap, coba lagi nanti
   Report(StringFormat("{\"id\":%I64d,\"event\":\"closed\",\"price\":%.2f,\"time\":%I64d,\"profit\":%.2f,\"reason\":\"%s\"}",
                       id, price, t, profit, ReasonName(reason)));
  }

// WATCH = jaga posisi (tutup saat waktunya habis), CLOSE = server minta tutup sekarang
void DoWatch(string &f[], const bool closeNow)
  {
   long  id      = StringToInteger(f[1]);
   ulong ticket  = (ulong)StringToInteger(f[2]);
   long  closeAt = StringToInteger(f[3]);
   if(ticket == 0)
      return;
   if(PositionSelectByTicket(ticket))
     {
      if((closeNow || (closeAt > 0 && (long)TimeGMT() >= closeAt)) && TradeAllowed())
         if(!Trade.PositionClose(ticket, (ulong)InpSlip))
            Print("SniperOrder: tutup #", ticket, " gagal ", Trade.ResultRetcode(), " ", Trade.ResultRetcodeDescription());
      return;
     }
   ReportClosed(id, ticket);
  }

void OnTimer()
  {
   SymbolSelect(InpSymbol, true);
   string cur = AccountInfoString(ACCOUNT_CURRENCY);
   string body = StringFormat("{\"spec\":{\"symbol\":\"%s\",\"currency\":\"%s\",\"value\":%.5f,\"vol_min\":%.2f,\"hedging\":%s,"
                              "\"trade_allowed\":%s,\"server\":\"%s\"},\"balance\":%.2f,\"equity\":%.2f,\"positions\":%d,"
                              "\"margin\":%.2f,\"margin_level\":%.1f,\"positions_all\":%d}",
                              InpSymbol, cur, ValuePerDollar(), SymbolInfoDouble(InpSymbol, SYMBOL_VOLUME_MIN),
                              AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING ? "true" : "false",
                              TradeAllowed() ? "true" : "false", AccountInfoString(ACCOUNT_SERVER),
                              AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_EQUITY), CountMine(),
                              AccountInfoDouble(ACCOUNT_MARGIN), AccountInfoDouble(ACCOUNT_MARGIN_LEVEL), PositionsTotal());   // 1.02: margin untuk Mata Kedua A11
   string out;
   if(!Http("poll", body, out))
      return;
   string lines[];
   int n = StringSplit(out, '\n', lines);
   for(int i = 0; i < n; i++)
     {
      string f[];
      int k = StringSplit(lines[i], '|', f);
      if(k >= 8 && f[0] == "OPEN")
         DoOpen(f);
      else
         if(k >= 4 && (f[0] == "WATCH" || f[0] == "CLOSE"))
            DoWatch(f, f[0] == "CLOSE");
     }
  }

int OnInit()
  {
   if(InpToken == "")
     {
      Print("SniperOrder: isi InpToken dulu");
      return(INIT_PARAMETERS_INCORRECT);
     }
   if(!SymbolSelect(InpSymbol, true))
     {
      Print("SniperOrder: simbol ", InpSymbol, " tidak ada di akun ini");
      return(INIT_PARAMETERS_INCORRECT);
     }
   Trade.SetExpertMagicNumber((ulong)InpMagic);
   Trade.SetDeviationInPoints((ulong)InpSlip);
   Trade.SetTypeFillingBySymbol(InpSymbol);
   EventSetTimer(InpSeconds);
   Print("SniperOrder: siap. Nilai 0,01 lot per $1 gerak = ", DoubleToString(ValuePerDollar(), 4), " ", AccountInfoString(ACCOUNT_CURRENCY),
         SizeOk() ? "" : " -> DITAHAN (lebih dari 1 sen atau akun bukan hedging)");
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
  }
//+------------------------------------------------------------------+
