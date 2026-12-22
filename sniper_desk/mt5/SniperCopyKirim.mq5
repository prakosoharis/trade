//+------------------------------------------------------------------+
//|                                              SniperCopyKirim.mq5 |
//| Pengirim salin-guru: dipasang di MT5 yang login ke akun guru     |
//| (password investor cukup, EA ini tidak pernah trading). Tiap     |
//| 0,2 detik semua posisi guru ditulis ke folder Common MT5, dibaca |
//| SniperCopySalin di MT5 lain pada komputer/VPS yang sama.         |
//+------------------------------------------------------------------+
#property copyright   "Sniper XAU Desk"
#property version     "1.00"
#property description "Pengirim salin-guru: menulis posisi akun ini untuk SniperCopySalin (tidak trading)."

input string InpChannel = "guru";    // nama saluran (harus sama dengan di SniperCopySalin)
input int    InpMs      = 200;       // jeda tulis (milidetik)

long   ConnSince = 0;                // sejak kapan terminal tersambung ke server broker

string FileName() { return "SniperCopy_" + InpChannel + ".txt"; }
string TmpName()  { return "SniperCopy_" + InpChannel + ".tmp"; }

int OnInit()
  {
   EventSetMillisecondTimer(MathMax(InpMs, 50));
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   Comment("");
  }

// baris H: detak (jam komputer), login, mata uang, saldo, ekuitas; baris P: satu posisi; baris E: jumlah posisi (tanda file utuh).
// Selama putus / 5 detik pertama sesudah tersambung, daftar posisi bisa sesaat kosong: file tidak diperbarui (Penyalin melihat data basi
// dan diam, bukan menutup salinan).
void OnTimer()
  {
   if(!TerminalInfoInteger(TERMINAL_CONNECTED))
     {
      ConnSince = 0;
      Comment("SniperCopyKirim: MT5 guru tidak tersambung ke server broker, data tidak dikirim");
      return;
     }
   if(ConnSince == 0)
      ConnSince = (long)TimeLocal();
   if((long)TimeLocal() - ConnSince < 5)
      return;
   int h = FileOpen(TmpName(), FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE)
     {
      Comment("SniperCopyKirim: gagal menulis file, error ", GetLastError());
      return;
     }
   FileWriteString(h, StringFormat("H|%I64d|%I64d|%s|%.2f|%.2f\r\n", (long)TimeLocal(), AccountInfoInteger(ACCOUNT_LOGIN),
                                   AccountInfoString(ACCOUNT_CURRENCY), AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_EQUITY)));
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      FileWriteString(h, StringFormat("P|%I64u|%s|%d|%.2f|%.8f|%.8f|%.8f|%I64d\r\n", ticket, PositionGetString(POSITION_SYMBOL),
                                      (int)PositionGetInteger(POSITION_TYPE), PositionGetDouble(POSITION_VOLUME),
                                      PositionGetDouble(POSITION_PRICE_OPEN), PositionGetDouble(POSITION_SL), PositionGetDouble(POSITION_TP),
                                      PositionGetInteger(POSITION_TIME)));
      n++;
     }
   FileWriteString(h, StringFormat("E|%d\r\n", n));
   FileClose(h);
   if(!FileMove(TmpName(), FILE_COMMON, FileName(), FILE_COMMON | FILE_REWRITE))
     {
      Comment("SniperCopyKirim: gagal mengganti file, error ", GetLastError());
      return;
     }
   Comment(StringFormat("SniperCopyKirim · saluran \"%s\" · %d posisi guru · ditulis %s", InpChannel, n, TimeToString(TimeLocal(), TIME_SECONDS)));
  }
//+------------------------------------------------------------------+
