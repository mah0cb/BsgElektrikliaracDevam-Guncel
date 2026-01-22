# EV Charge Station — WebSocket Anomaly Demo 🔋

**Elektrikli Araç Şarj İstasyonu Simülasyonu ve Anomali Tespit Sistemi**

Bu proje, WebSocket üzerinden çalışan bir şarj istasyonu yönetim sistemi (CSMS) simülasyonudur. Kural tabanlı ve AI destekli anomali tespiti ile güvenlik açıklarını ve anormal davranışları tespit eder.

## 🏗️ Proje Yapısı

| Dosya | Açıklama |
|-------|----------|
| `server.py` | CSMS (Charge Station Management System) - WebSocket sunucu + Stats API |
| `station.py` | Şarj istasyonu simülatörü (çeşitli senaryolar) |
| `rules.py` | Kural tabanlı anomali tespit motoru |
| `alerts.py` | Webhook bildirim sistemi (Slack/Discord/Teams) |
| `ai_model.py` | IsolationForest ML modeli eğitimi |
| `ai_prepare.py` | Veri hazırlama (JSONL → CSV) |
| `streamlit_app.py` | Canlı izleme dashboard'u |

## 🚀 Kurulum ve Çalıştırma

```bash
# 1) Sanal ortam (önerilir)
python -m venv .venv
# Linux/Mac:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate

# 2) Gerekli paketler
pip install -r requirements.txt

# 3) Sunucuyu başlat
python server.py

# 4) Başka bir terminalde Streamlit dashboard'u başlat
streamlit run streamlit_app.py

# 5) Başka bir terminalde istasyonu çalıştır
python station.py --scenario normal
```

## 📊 Mevcut Senaryolar

### Temel Senaryolar
| Senaryo | Açıklama | Sonuç |
|---------|----------|-------|
| `normal` | Normal şarj işlemi | Sorunsuz tamamlanır |
| `power_spike` | Fiziksel olarak imkansız güç değeri (40kW) | HIGH: STOP_CHARGE |
| `non_monotonic_energy` | Enerji sayacı geriye gider | HIGH: STOP_CHARGE |
| `timestamp_drift` | Mesaj zaman damgası tutarsızlığı (MitM simülasyonu) | MEDIUM: Uyarı |
| `weak_encryption` | Şifrelenmemiş veri iletimi | LOW: Log |
| `unauthorized` | Kimlik doğrulama olmadan bağlantı | HIGH: STOP_CHARGE |
| `firmware_mismatch` | İzin verilmeyen firmware versiyonu | MEDIUM: Uyarı |

### 🆕 Yeni Eklenen Senaryolar
| Senaryo | Açıklama | Sonuç |
|---------|----------|-------|
| `temperature_spike` | Batarya sıcaklığı tehlikeli seviyeye yükselir (thermal runaway) | HIGH: STOP_CHARGE |
| `rapid_reconnect` | DoS saldırısı simülasyonu - hızlı bağlan/kes döngüsü | Sunucu stres testi |

### Kullanım Örnekleri

```bash
# Normal şarj
python station.py --scenario normal

# Sıcaklık anomalisi (batarya yangın riski simülasyonu)
python station.py --scenario temperature_spike

# DoS saldırısı simülasyonu (10 kez hızlı bağlantı)
python station.py --scenario rapid_reconnect --reconnect-count 10
```

## 🔔 Bildirim Sistemi (Alerts)

Sistem, anomali tespit ettiğinde webhook üzerinden bildirim gönderebilir. Slack, Discord ve Microsoft Teams ile uyumludur.

### Yapılandırma (Ortam Değişkenleri)

```bash
# Webhook URL (Slack, Discord, vb.)
export ALERT_WEBHOOK_URL="https://hooks.slack.com/services/..."

# Minimum bildirim seviyesi (LOW, MEDIUM, HIGH)
export ALERT_SEVERITY="MEDIUM"

# Aynı tip alert için bekleme süresi (saniye)
export ALERT_COOLDOWN="60"
```

### Örnek Bildirim Çıktısı
```
🔴 ALERT [HIGH] conn#3
   Code: TEMP_CRITICAL
   Msg:  KRİTİK SICAKLIK: 67°C - Yangın riski!
   Action: STOP_CHARGE
```

## 📈 İstatistik API

Sunucu, `http://localhost:8766` adresinde JSON formatında istatistik sunar.

```bash
# İstatistikleri sorgula
curl http://localhost:8766
```

### Örnek Yanıt
```json
{
  "start_time": 1706000000.0,
  "total_connections": 15,
  "active_connections": 2,
  "total_messages": 450,
  "anomalies_detected": 7,
  "stops_issued": 3,
  "uptime_human": "1h 23m 45s",
  "alert_stats": {
    "total_alerts": 7,
    "alerts_by_severity": {"LOW": 2, "MEDIUM": 3, "HIGH": 2}
  }
}
```

## 🤖 AI Modeli

IsolationForest tabanlı anomali tespiti. Kural motorunun yakalayamadığı örüntüleri tespit eder.

```bash
# 1) Veri topla (birkaç senaryo çalıştır)
python station.py --scenario normal
python station.py --scenario power_spike
# ... vb.

# 2) Veriyi hazırla
python ai_prepare.py

# 3) Modeli eğit
python ai_model.py
```

## 🌡️ Sıcaklık Anomali Tespiti

Yeni eklenen sıcaklık kontrolü üç farklı anomaliyi tespit eder:

| Anomali Kodu | Eşik | Seviye | Açıklama |
|--------------|------|--------|----------|
| `TEMP_WARNING` | ≥45°C | MEDIUM | Yüksek sıcaklık uyarısı |
| `TEMP_CRITICAL` | ≥60°C | HIGH | Kritik - yangın riski, acil durdurma |
| `TEMP_RAPID_RISE` | >5°C/dk | HIGH | Hızlı sıcaklık artışı (thermal runaway belirtisi) |

## 📺 Streamlit Dashboard

Canlı izleme paneli şu bilgileri gösterir:
- Toplam olay sayısı
- Aktif bağlantılar
- Anomali sayısı ve dağılımı
- Güç (kW) zaman serisi grafiği
- Son olaylar tablosu

```bash
streamlit run streamlit_app.py
```

## 🔧 Yapılandırma

### Kural Eşikleri (`rules.py`)
```python
MAX_POWER_KW = 22.0        # Maksimum güç (kW)
MAX_CURRENT_A = 32.0       # Maksimum akım (A)
VOLTAGE_RANGE = (190, 260) # Voltaj aralığı (V)
TEMP_WARNING = 45.0        # Sıcaklık uyarı (°C)
TEMP_CRITICAL = 60.0       # Sıcaklık kritik (°C)
```

### İzin Verilen Firmware Versiyonları
```python
ALLOWED_FW = {"1.2.3", "1.2.4"}
```

## 🎯 Simüle Edilen Güvenlik Problemleri

Bu proje, EV şarj sistemlerindeki dört ana güvenlik açığını simüle eder:

1. **Zayıf Şifreleme** (`weak_encryption`) - Şifrelenmemiş veri iletimi
2. **Yetkisiz Erişim** (`unauthorized`) - Kimlik doğrulama bypass
3. **MitM Saldırıları** (`timestamp_drift`) - Mesaj manipülasyonu
4. **Veri Sahteciliği** (`power_spike`, `non_monotonic_energy`) - Enerji hırsızlığı
5. **Firmware Uyumsuzluğu** (`firmware_mismatch`) - Güvenilmeyen yazılım
6. **🆕 Termal Güvenlik** (`temperature_spike`) - Batarya yangın riski
7. **🆕 DoS Saldırıları** (`rapid_reconnect`) - Kaynak tüketimi

## 📝 Notlar

- WebSocket portu: `8765` (varsayılan)
- Stats API portu: `8766` (varsayılan)
- Log dosyası: `data/events.jsonl`
- AI model: `data/ai_model.joblib`

## 📋 Gereksinimler

```
websockets>=12.0
pandas>=2.2.0
streamlit>=1.38.0
aiohttp>=3.9.0
scikit-learn>=1.4.0
joblib>=1.3.0
numpy>=1.26.0
```
