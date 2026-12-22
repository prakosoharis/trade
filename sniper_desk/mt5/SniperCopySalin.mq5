//+------------------------------------------------------------------+
//|                                              SniperCopySalin.mq5 |
//| Penyalin salin-guru: dipasang di MT5 akun penyalin (akun hedging |
//| khusus, BUKAN akun bot). Membaca posisi guru dari SniperCopyKirim |
//| (folder Common MT5, komputer/VPS yang sama) lalu membuka posisi  |
//| searah dengan SL/TP guru, ikut menggeser SL/TP, menutup sebagian |
//| dan menutup saat guru menutup.                                    |
//| Rem: posisi guru yang sudah lewat waktu / harganya sudah lari    |
//| tidak dikejar; lot maksimum; jumlah posisi maksimum; rem darurat  |
//| ekuitas (semua salinan ditutup, berhenti menyalin).              |
//| Syarat: tombol Algo Trading menyala.                             |
//+------------------------------------------------------------------+
#property copyright   "Sniper XAU Desk"
#property version     "1.00"
#property description "Penyalin salin-guru: mengikuti posisi akun guru dari SniperCopyKirim."

#include <Trade/Trade.mqh>

enum LotMode
  {
   LOT_SALDO = 0,   // sebanding saldo (lot guru x saldo saya / saldo guru)
   LOT_SAMA  = 1,   // sama dengan lot guru
   LOT_TETAP = 2    // lot tetap
  };

input string  InpChannel    = "guru";     // nama saluran (harus sama dengan di SniperCopyKirim)
input LotMode InpLotMode    = LOT_SALDO;  // cara hitung lot
input double  InpFactor     = 1.0;        // pengali lot (mode sebanding saldo / sama dengan guru)
input double  InpFixedLot   = 0.01;       // lot (mode lot tetap)
input bool    InpMinIfSmall = true;       // hitungan di bawah lot minimum: pakai lot minimum (false = tidak disalin)
input double  InpMaxLot     = 0.05;       // lot maksimum per posisi salinan
input int     InpMaxPos     = 20;         // posisi salinan terbuka paling banyak
input int     InpMaxDevPts  = 200;        // harga sudah lari dari harga masuk guru lebih dari ini (point; emas 200 = $2): tidak disalin
input int     InpMaxAgeSec  = 120;        // posisi guru lebih tua dari ini (detik): tidak disalin
input bool    InpCopyOld    = false;      // salin posisi guru yang sudah terbuka saat EA dipasang
input double  InpStopPct    = 30.0;       // rem darurat: ekuitas turun % dari saldo tertinggi -> tutup semua salinan & berhenti (0 = mati)
input int     InpStaleSec   = 10;         // data guru lebih tua dari ini (detik) = Pengirim mati, tidak ada tindakan
input string  InpSymFrom    = "";         // ganti nama simbol guru: teks ini ...
input string  InpSymTo      = "";         // ... menjadi teks ini (kosongkan bila simbol sama)
input int     InpSlip       = 100;        // selip harga maksimum (point)
input int     InpMs         = 200;        // jeda baca (milidetik)

struct Master { ulong ticket; string sym; int type; double vol, open, sl, tp; long time; };
struct Rec    { ulong ticket; double mvol, cvol; };   // posisi guru yang sudah diproses: lot guru & lot salinan saat buka (0 = tidak disalin)
struct Try    { ulong key; long at; };                // tindakan yang baru gagal, dicoba lagi 3 detik kemudian

CTrade Trade;
Master M[];
Rec    Done[];
Try    Tries[];
long   Hb = 0, MLogin = 0, PruneAt = 0, FirstLogin = 0;
double MBal = 0, Peak = 0;
string MCur = "", Note = "";
bool   Ready = false, Stopped = false, Hedging = false;

string DoneFile() { return "SniperCopy_" + InpChannel + "_" + IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)) + ".done"; }

bool TradeAllowed()
  {
   return TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED);
  }

// saldo dalam dolar: akun cent (USC / CNT) dibagi 100
double ToUsd(double v, string cur)
  {
   StringToUpper(cur);
   return (StringFind(cur, "USC") == 0 || cur == "CNT") ? v / 100.0 : v;
  }

string MapSym(const string s)
  {
   if(InpSymFrom == "")
      return s;
   string r = s;
   StringReplace(r, InpSymFrom, InpSymTo);
   return r;
  }

//--- catatan posisi guru yang sudah diproses (disimpan di file agar tahan EA dipasang ulang)
int FindDone(const ulong t)
  {
   for(int i = 0; i < ArraySize(Done); i++)
      if(Done[i].ticket == t)
         return i;
   return -1;
  }

void SaveDone()
  {
   int h = FileOpen(DoneFile(), FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE)
      return;
   for(int i = 0; i < ArraySize(Done); i++)
      FileWriteString(h, StringFormat("%I64u|%.2f|%.2f\r\n", Done[i].ticket, Done[i].mvol, Done[i].cvol));
   FileClose(h);
  }

void LoadDone()
  {
   ArrayResize(Done, 0);
   int h = FileOpen(DoneFile(), FILE_READ | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE)
      return;
   while(!FileIsEnding(h))
     {
      string line = FileReadString(h), p[];
      StringTrimRight(line);
      if(StringSplit(line, '|', p) < 3)
         continue;
      int n = ArraySize(Done);
      ArrayResize(Done, n + 1);
      Done[n].ticket = (ulong)StringToInteger(p[0]);
      Done[n].mvol = StringToDouble(p[1]);
      Done[n].cvol = StringToDouble(p[2]);
     }
   FileClose(h);
  }

void AddDone(const ulong t, const double mv, const double cv)
  {
   int n = ArraySize(Done);
   ArrayResize(Done, n + 1);
   Done[n].ticket = t;
   Done[n].mvol = mv;
   Done[n].cvol = cv;
   SaveDone();
  }

void Skip(const Master &m, const string why)
  {
   AddDone(m.ticket, m.vol, 0);
   Print("SniperCopySalin: posisi guru #", m.ticket, " ", m.sym, " tidak disalin: ", why);
  }

//--- jeda coba ulang sesudah gagal
bool Wait(const ulong key)
  {
   for(int i = 0; i < ArraySize(Tries); i++)
      if(Tries[i].key == key)
         return (long)TimeLocal() - Tries[i].at < 3;
   return false;
  }

void Fail(const ulong key)
  {
   for(int i = 0; i < ArraySize(Tries); i++)
      if(Tries[i].key == key)
        {
         Tries[i].at = (long)TimeLocal();
         return;
        }
   int n = ArraySize(Tries);
   ArrayResize(Tries, n + 1);
   Tries[n].key = key;
   Tries[n].at = (long)TimeLocal();
  }

//--- data guru
int FindMaster(const ulong t)
  {
   for(int i = 0; i < ArraySize(M); i++)
      if(M[i].ticket == t)
         return i;
   return -1;
  }

bool ReadMaster()
  {
   int h = FileOpen("SniperCopy_" + InpChannel + ".txt", FILE_READ | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ | FILE_SHARE_WRITE);
   if(h == INVALID_HANDLE)
      return false;
   ArrayResize(M, 0);
   Hb = 0;
   int total = -1;
   while(!FileIsEnding(h))
     {
      string line = FileReadString(h), p[];
      StringTrimRight(line);
      int k = StringSplit(line, '|', p);
      if(k >= 6 && p[0] == "H")
        {
         Hb = StringToInteger(p[1]);
         MLogin = StringToInteger(p[2]);
         MCur = p[3];
         MBal = StringToDouble(p[4]);
        }
      else
         if(k >= 9 && p[0] == "P")
           {
            int n = ArraySize(M);
            ArrayResize(M, n + 1);
            M[n].ticket = (ulong)StringToInteger(p[1]);
            M[n].sym = p[2];
            M[n].type = (int)StringToInteger(p[3]);
            M[n].vol = StringToDouble(p[4]);
            M[n].open = StringToDouble(p[5]);
            M[n].sl = StringToDouble(p[6]);
            M[n].tp = StringToDouble(p[7]);
            M[n].time = StringToInteger(p[8]);
           }
         else
            if(k >= 2 && p[0] == "E")
               total = (int)StringToInteger(p[1]);
     }
   FileClose(h);
   return Hb > 0 && total == ArraySize(M);          // file utuh: jumlah posisi sama dengan tanda akhir
  }

//--- posisi salinan di akun ini: magic = nomor tiket posisi guru
ulong RawCopy(const ulong mt, double &vol)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t > 0 && (ulong)PositionGetInteger(POSITION_MAGIC) == mt)
        {
         vol = PositionGetDouble(POSITION_VOLUME);
         return t;
        }
     }
   return 0;
  }

// hanya posisi yang tercatat dibuka EA ini (posisi lain di akun tidak pernah disentuh)
bool IsCopy(const ulong magic)
  {
   if(magic == 0)
      return false;
   int d = FindDone(magic);
   return d >= 0 && Done[d].cvol > 0;
  }

int CountCopies()
  {
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetTicket(i) > 0 && IsCopy((ulong)PositionGetInteger(POSITION_MAGIC)))
         n++;
   return n;
  }

//--- lot
double NormDown(const string sym, double v)
  {
   double st = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   if(st <= 0)
      st = 0.01;
   return NormalizeDouble(MathFloor(v / st + 1e-9) * st, 2);
  }

double CalcLot(const Master &m, const string sym)
  {
   double v;
   if(InpLotMode == LOT_TETAP)
      v = InpFixedLot;
   else
      if(InpLotMode == LOT_SAMA)
         v = m.vol * InpFactor;
      else
        {
         double mb = ToUsd(MBal, MCur);
         if(mb <= 0)
            return 0;
         v = m.vol * ToUsd(AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoString(ACCOUNT_CURRENCY)) / mb * InpFactor;
        }
   v = NormDown(sym, MathMin(v, InpMaxLot));
   double mn = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   if(v < mn)
      v = InpMinIfSmall ? mn : 0;
   if(mx > 0 && v > mx)
      v = mx;
   return v;
  }

bool Sent()
  {
   uint rc = Trade.ResultRetcode();
   return rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_DONE_PARTIAL || rc == TRADE_RETCODE_PLACED;
  }

//--- tutup / tutup sebagian / samakan SL-TP mengikuti guru
void Sync()
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0)
         continue;
      ulong mt = (ulong)PositionGetInteger(POSITION_MAGIC);
      if(!IsCopy(mt) || Wait(t))
         continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      double vol = PositionGetDouble(POSITION_VOLUME), sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      int k = FindMaster(mt);
      if(k < 0)
        {
         if(Trade.PositionClose(t, InpSlip) && Sent())
            Print("SniperCopySalin: guru menutup #", mt, ", salinan #", t, " ditutup");
         else
           {
            Fail(t);
            Print("SniperCopySalin: tutup #", t, " gagal ", Trade.ResultRetcode(), " ", Trade.ResultRetcodeDescription());
           }
         continue;
        }
      int d = FindDone(mt);
      if(Done[d].mvol > 0 && M[k].vol < Done[d].mvol - 1e-9)     // guru menutup sebagian
        {
         double want = NormDown(sym, Done[d].cvol * M[k].vol / Done[d].mvol);
         double step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
         if(vol - want >= step - 1e-9)
           {
            bool ok = want < SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN) ? Trade.PositionClose(t, InpSlip)
                      : Trade.PositionClosePartial(t, NormalizeDouble(vol - want, 2), InpSlip);
            if(ok && Sent())
               Print("SniperCopySalin: guru menutup sebagian #", mt, ", salinan #", t, " tinggal ", DoubleToString(want, 2), " lot");
            else
              {
               Fail(t);
               Print("SniperCopySalin: tutup sebagian #", t, " gagal ", Trade.ResultRetcode(), " ", Trade.ResultRetcodeDescription());
              }
            continue;
           }
        }
      double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
      if(MathAbs(M[k].sl - sl) > pt / 2 || MathAbs(M[k].tp - tp) > pt / 2)
        {
         int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
         if(!(Trade.PositionModify(t, NormalizeDouble(M[k].sl, dg), NormalizeDouble(M[k].tp, dg)) && Sent()))
           {
            Fail(t);
            Print("SniperCopySalin: ubah SL/TP #", t, " gagal ", Trade.ResultRetcode(), " ", Trade.ResultRetcodeDescription());
           }
        }
     }
  }

//--- buka salinan untuk posisi guru yang baru
void Open()
  {
   int open = CountCopies();
   for(int k = 0; k < ArraySize(M); k++)
     {
      ulong mt = M[k].ticket;
      if(FindDone(mt) >= 0 || Wait(mt))
         continue;
      double v = 0;
      if(RawCopy(mt, v) > 0)              // salinan sudah ada tapi belum tercatat (EA terhenti di tengah jalan)
        {
         AddDone(mt, M[k].vol, v);
         continue;
        }
      string sym = MapSym(M[k].sym);
      if(!SymbolSelect(sym, true))
        {
         Skip(M[k], "simbol " + sym + " tidak ada di akun ini");
         continue;
        }
      if(M[k].type != POSITION_TYPE_BUY && M[k].type != POSITION_TYPE_SELL)
         continue;
      if((long)TimeCurrent() - M[k].time > InpMaxAgeSec)
        {
         Skip(M[k], "sudah terbuka lebih dari " + IntegerToString(InpMaxAgeSec) + " detik");
         continue;
        }
      MqlTick tk;
      if(!SymbolInfoTick(sym, tk))
         continue;
      bool buy = M[k].type == POSITION_TYPE_BUY;
      double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
      double dev = (buy ? tk.ask - M[k].open : M[k].open - tk.bid) / pt;
      if(dev > InpMaxDevPts)
        {
         Skip(M[k], "harga sudah lari " + DoubleToString(dev, 0) + " point dari harga masuk guru");
         continue;
        }
      double out = buy ? tk.bid : tk.ask;
      if((M[k].sl > 0 && (buy ? out <= M[k].sl : out >= M[k].sl)) || (M[k].tp > 0 && (buy ? out >= M[k].tp : out <= M[k].tp)))
        {
         Skip(M[k], "harga sudah melewati SL/TP guru");
         continue;
        }
      if(open >= InpMaxPos)
        {
         Skip(M[k], "sudah " + IntegerToString(open) + " posisi salinan terbuka (batas)");
         continue;
        }
      double lot = CalcLot(M[k], sym);
      if(lot <= 0)
        {
         Skip(M[k], "lot hitungan di bawah lot minimum");
         continue;
        }
      int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      double sl = NormalizeDouble(M[k].sl, dg), tp = NormalizeDouble(M[k].tp, dg);
      Trade.SetExpertMagicNumber(mt);
      Trade.SetTypeFillingBySymbol(sym);
      bool ok = buy ? Trade.Buy(lot, sym, 0, sl, tp, "SniperCopy") : Trade.Sell(lot, sym, 0, sl, tp, "SniperCopy");
      if(ok && Sent())
        {
         AddDone(mt, M[k].vol, lot);
         open++;
         Print("SniperCopySalin: salin #", mt, " ", buy ? "BELI " : "JUAL ", sym, " ", DoubleToString(lot, 2), " lot (guru ",
               DoubleToString(M[k].vol, 2), "), SL ", DoubleToString(sl, dg), " TP ", DoubleToString(tp, dg));
        }
      else
         if(Trade.ResultRetcode() == TRADE_RETCODE_INVALID_STOPS)
            Skip(M[k], "SL/TP guru terlalu dekat harga sekarang");
         else
           {
            Fail(mt);                         // dicoba lagi selama belum lewat batas waktu / harga
            Print("SniperCopySalin: buka salinan #", mt, " gagal ", Trade.ResultRetcode(), " ", Trade.ResultRetcodeDescription());
           }
     }
  }

void CloseAll()
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsCopy((ulong)PositionGetInteger(POSITION_MAGIC)) || Wait(t))
         continue;
      if(!(Trade.PositionClose(t, InpSlip) && Sent()))
         Fail(t);
     }
  }

// buang catatan posisi guru yang sudah tutup dan tidak punya salinan lagi
void Prune()
  {
   if((long)TimeLocal() - PruneAt < 30)
      return;
   PruneAt = (long)TimeLocal();
   Rec keep[];
   int n = 0;
   for(int i = 0; i < ArraySize(Done); i++)
     {
      double v = 0;
      if(FindMaster(Done[i].ticket) < 0 && RawCopy(Done[i].ticket, v) == 0)
         continue;
      ArrayResize(keep, n + 1);
      keep[n++] = Done[i];
     }
   if(n != ArraySize(Done))
     {
      ArrayResize(Done, n);
      for(int i = 0; i < n; i++)
         Done[i] = keep[i];
      SaveDone();
     }
   ArrayResize(Tries, 0);
  }

void Show(const string line)
  {
   double mb = ToUsd(MBal, MCur), me = ToUsd(AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoString(ACCOUNT_CURRENCY));
   string lot = InpLotMode == LOT_TETAP ? "lot tetap " + DoubleToString(InpFixedLot, 2)
                : InpLotMode == LOT_SAMA ? "lot guru x " + DoubleToString(InpFactor, 2)
                : "lot guru x " + DoubleToString(mb > 0 ? me / mb * InpFactor : 0, 4) + " (sebanding saldo)";
   Comment(StringFormat("SniperCopySalin · saluran \"%s\" · guru login %I64d\n%s\nPosisi guru %d · salinan terbuka %d · %s · maks %.2f lot\n"
                        "Rem darurat: %s%s", InpChannel, MLogin, line, ArraySize(M), CountCopies(), lot, InpMaxLot,
                        InpStopPct > 0 ? StringFormat("ekuitas < %.2f (saldo tertinggi %.2f - %.0f%%)", Peak * (1 - InpStopPct / 100), Peak, InpStopPct) : "mati",
                        Note == "" ? "" : "\n" + Note));
  }

int OnInit()
  {
   Hedging = AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
   Trade.SetDeviationInPoints(InpSlip);
   LoadDone();
   Peak = AccountInfoDouble(ACCOUNT_BALANCE);
   EventSetMillisecondTimer(MathMax(InpMs, 50));
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   Comment("");
  }

void OnTimer()
  {
   if(!Hedging)
     {
      Comment("SniperCopySalin: akun ini bukan akun hedging. Pakai akun hedging khusus untuk salin-guru.");
      return;
     }
   if(!ReadMaster())
     {
      Comment("SniperCopySalin: data guru belum ada / belum utuh. Pasang SniperCopyKirim (saluran \"", InpChannel, "\") di MT5 akun guru, di komputer/VPS yang sama.");
      return;
     }
   if(MLogin == AccountInfoInteger(ACCOUNT_LOGIN))
     {
      Comment("SniperCopySalin: data guru berasal dari akun ini sendiri. Pasang SniperCopySalin di MT5 akun penyalin, bukan di akun guru.");
      return;
     }
   if(FirstLogin == 0)
      FirstLogin = MLogin;
   if(MLogin != FirstLogin)
     {
      Comment(StringFormat("SniperCopySalin: akun guru berganti (%I64d -> %I64d). Tidak ada tindakan. Pasang ulang EA bila memang disengaja.", FirstLogin, MLogin));
      return;
     }
   long age = (long)TimeLocal() - Hb;
   if(age > InpStaleSec || age < -60)
     {
      Show(StringFormat("DATA GURU BASI (%I64d detik): MT5 guru / SniperCopyKirim mati. Tidak ada tindakan sampai data segar.", age));
      return;
     }
   Peak = MathMax(Peak, AccountInfoDouble(ACCOUNT_BALANCE));
   if(!Ready)                             // data segar pertama: posisi guru yang sudah terbuka tidak dikejar
     {
      for(int k = 0; k < ArraySize(M) && !InpCopyOld; k++)
        {
         double v = 0;
         if(FindDone(M[k].ticket) < 0 && RawCopy(M[k].ticket, v) == 0)
            AddDone(M[k].ticket, M[k].vol, 0);
        }
      Ready = true;
     }
   if(InpStopPct > 0 && !Stopped && AccountInfoDouble(ACCOUNT_EQUITY) < Peak * (1 - InpStopPct / 100))
     {
      Stopped = true;
      Note = StringFormat("REM DARURAT %s: ekuitas %.2f turun lebih dari %.0f%% dari saldo tertinggi %.2f. Semua salinan ditutup, EA berhenti menyalin. "
                          "Pasang ulang EA untuk mulai lagi.", TimeToString(TimeLocal()), AccountInfoDouble(ACCOUNT_EQUITY), InpStopPct, Peak);
      Print("SniperCopySalin: ", Note);
      Alert("SniperCopySalin: rem darurat, semua salinan ditutup");
     }
   if(!TradeAllowed())
     {
      Show("Algo Trading MATI: salinan tidak bisa dibuka/ditutup.");
      return;
     }
   if(Stopped)
     {
      CloseAll();
      Show("BERHENTI (rem darurat).");
      return;
     }
   Sync();
   Open();
   Prune();
   Show(StringFormat("Data guru %I64d detik lalu · berjalan", age));
  }
//+------------------------------------------------------------------+
