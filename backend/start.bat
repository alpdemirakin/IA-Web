@echo off
echo.
echo  IA Backend Baslatiliyor...
echo  ================================
echo.

pip install flask flask-cors -q

echo.
echo  Admin Paneli : http://localhost:5000/admin/
echo  Kullanici    : admin
echo  Sifre        : ia_admin_2024
echo.
echo  --- E-POSTA AYARLARI (istege bagli) ---
echo  Gmail ile mail gondermek icin asagidaki satirlari
echo  bu dosyadan duzenleyin veya cmd'de elle tanimlayabilirsiniz:
echo.
echo    set SMTP_USER=gmail_adresiniz@gmail.com
echo    set SMTP_PASS=gmail_uygulama_sifresi
echo    set CONTACT_TO=oznur.ozturk@ia.com.tr
echo.
echo  Gmail Uygulama Sifresi: myaccount.google.com ^> Guvenlik ^> 2FA ^> Uygulama Sifreleri
echo  ----------------------------------------
echo.
echo  Durdurmak icin Ctrl+C
echo  --------------------------------
echo.

REM E-posta ayarlarini buraya girebilirsiniz (isteğe bağlı):
REM set SMTP_USER=gmail_adresiniz@gmail.com
REM set SMTP_PASS=uygulama_sifreniz
REM set CONTACT_TO=oznur.ozturk@ia.com.tr

python "%~dp0app.py"

pause
