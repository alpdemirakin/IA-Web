# IA Backend — Kurulum ve Kullanım

## Gereksinimler
- Python 3.10+

## Kurulum (bir kez)

```bash
cd backend
pip install -r requirements.txt
```

## Çalıştırma

```bash
python app.py
```

Sunucu `http://localhost:5000` adresinde başlar.

## Admin Girişi

Tarayıcıda açın: `admin/index.html`

| Alan | Değer |
|------|-------|
| Kullanıcı adı | `admin` |
| Şifre | `ia_admin_2024` |

> **Güvenlik:** Şifreyi değiştirmek için backend'i şu env değişkenleriyle başlatın:
> ```bash
> ADMIN_USER=benimadmin ADMIN_PASS=guclusifre python app.py
> ```

## API Özeti

| Endpoint | Method | Auth | Açıklama |
|----------|--------|------|----------|
| `/api/auth/login` | POST | — | Giriş, token alır |
| `/api/auth/logout` | POST | ✓ | Çıkış |
| `/api/publications` | GET | — | Tüm yayınlar (public) |
| `/api/publications` | POST | ✓ | Yeni yayın oluştur |
| `/api/publications/<id>` | PUT | ✓ | Yayın güncelle |
| `/api/publications/<id>` | DELETE | ✓ | Yayın sil |
| `/api/publications/<id>/file` | POST | ✓ | Dosya yükle |
| `/api/publications/<id>/file` | GET | — | Dosya indir |

## Dosyalar

```
backend/
  app.py          — Flask uygulaması
  requirements.txt
  ia.db           — SQLite veritabanı (otomatik oluşur)
  uploads/        — Yüklenen PDF dosyaları (otomatik oluşur)

admin/
  index.html      — Admin giriş sayfası
  dashboard.html  — Yayın yönetim paneli
```
