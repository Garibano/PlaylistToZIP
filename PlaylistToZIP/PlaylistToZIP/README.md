# PlaylistToZIP — YT Music, YouTube ve Spotify listelerini MP3 olarak ZIP'le

YouTube Music, YouTube ve **Spotify** oynatma listelerini MP3 olarak indirip tek bir ZIP dosyasına koyan Windows uygulaması.

- Linki yapıştır, kaliteyi seç, **İndir ve ZIP'le**'ye bas.
- Sanatçı, başlık etiketleri ve kapak resmi MP3'lere gömülür.
- **ffmpeg otomatik kurulur.** Bilgisayarda zaten varsa indirme atlanır.
- Spotify için hesap girişi ya da API anahtarı gerekmez.
- YouTube'daki özel listeler için tarayıcı oturumunu (Chrome, Edge, Firefox, Brave) kullanabilir.

## Kurulum

1. Sağdaki **[Releases](../../releases)** bölümüne gir ve en son sürümdeki `YTMusicMP3Zip-x.y.z.zip` dosyasını indir.
2. Zip'i aç (sağ tık → **Tümünü ayıkla**), içindeki `YTMusicMP3Zip-Setup-x.y.z.exe` dosyasını çalıştır.
3. Kurulum sihirbazını **İleri** diyerek tamamla. Yönetici izni gerekmez.
4. Bilgisayarında ffmpeg yoksa kurulum sırasında kendiliğinden indirilir (yalnızca bir kez, birkaç dakika sürebilir). Varsa bu adım atlanır.

> **"Windows bilgisayarınızı korudu" uyarısı çıkarsa:** Uygulama kod imzalı olmadığı için Windows SmartScreen uyarı verebilir. **Ek bilgi → Yine de çalıştır**'a bas. Bazı antivirüsler de yanlışlıkla şüpheli bulabilir.

## Kullanım

1. Uygulamayı Başlat menüsünden aç.
2. Oynatma listesinin linkini kopyala ve uygulamadaki kutuya yapıştır:
   - **YouTube Music / YouTube:** Listeyi aç → **Paylaş** → linki kopyala.
   - **Spotify:** Listeyi aç → **⋯** → **Paylaş** → **Oynatma listesi bağlantısını kopyala**.
3. MP3 kalitesini (128–320 kbps) ve kayıt klasörünü seç.
4. **İndir ve ZIP'le**'ye bas. Bitince **ZIP'i klasörde göster** butonuyla dosyaya ulaşabilirsin.

## Spotify nasıl çalışıyor?

Spotify şarkıları korumalı olduğu için doğrudan indirilemez. Uygulama listedeki şarkı adlarını ve sanatçıları okur, her şarkıyı **YouTube'da arar** ve bulduğu sonucu MP3 olarak indirir. Bu yüzden:

- Eşleşme bazen birebir olmayabilir (canlı kayıt, remix, farklı versiyon gelebilir).
- Spotify'dan genelde **ilk 100 şarkı** okunabiliyor, daha uzun listeleri parçalara bölmen gerekebilir.
- Liste **herkese açık** olmalı. Spotify'ın kendi hazırladığı listeler (Daylist, Discover Weekly vb.) okunamayabilir.
- Dosyaların adı ve etiketleri Spotify'daki sanatçı/şarkı adıyla yazılır.

## Sorun giderme

- **"Hiç şarkı indirilemedi" (YouTube):** Liste **herkese açık** ya da **liste dışı** olmalı. Recap, Mix, Beğenilenler gibi hesaba özel listelerde **Tarayıcı oturumu** seçeneğinden kullandığın tarayıcıyı seç (tarayıcıyı kapatman gerekebilir).
- **"Spotify listesinden şarkı okunamadı":** Listenin herkese açık olduğundan emin ol, kendi oluşturduğun bir listeyle dene.
- **ffmpeg kurulamadı:** İnternet bağlantını kontrol edip uygulamayı yeniden aç, tekrar dener.
- **Bir gün indirme çalışmaz olursa:** YouTube ve Spotify sık değişir. [Releases](../../releases) sayfasında yeni bir sürüm olup olmadığına bak.

## Yasal not

YouTube ve Spotify'ın kullanım şartları içerik indirmeye izin vermez ve müzikler telif hakkıyla korunur. Bu araç yalnızca hakkına sahip olduğun veya indirme iznin bulunan içerikler için, kişisel kullanım amacıyla tasarlanmıştır. Sorumluluk kullanıcıya aittir. Bu proje Spotify, YouTube veya Google ile bağlantılı değildir.
