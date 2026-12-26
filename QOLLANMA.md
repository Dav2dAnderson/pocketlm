# PocketLM — Foydalanish qo‘llanmasi (Test versiya)

**PocketLM** — pullik obunalarsiz, to‘g‘ridan-to‘g‘ri o‘z kompyuteringizda (lokal) ishlaydigan shaxsiy hujjat yordamchisi. Yuklangan fayllar ichidan kerakli ma’lumotlarni topib, savollaringizga javob beradi.

> ⚠️ **Muhim eslatma:**
> - Ushbu dastur hozircha **test (MVP)** bosqichida va **Windows** tizimi uchun moslashtirilgan.
> - **O‘rnatish bosqichida internet talab qilinadi** (kutubxonalar, Ollama va ~1 GB hajmdagi AI modelni yuklab olish uchun). O‘rnatish tugagach, dastur **to‘liq oflayn (internetsiz)** ishlaydi.

---

## 1. Tayyorgarlik (faqat birinchi marta)

1. Kompyuteringizda **Python (3.12 yoki undan yuqori)** o‘rnatilgan bo‘lishi kerak.
   - Agar o‘rnatilmagan bo‘lsa, [python.org](https://www.python.org/downloads/) saytidan yuklab oling.
   - O‘rnatish oynasida **"Add Python to PATH"** katakchasini belgilashni unutmang.
2. Yuklab olingan **`PocketLM-Windows.zip`** arxivini istalgan papkaga oching (*Extract All* / *Извлечь всё*).
   - *Maslahat:* Arxivni kirillcha harflarsiz oddiy papkaga (masalan, `D:\PocketLM` yoki `C:\PocketLM`) ochish tavsiya etiladi.

---

## 2. O‘rnatish (`install.bat`) — *Internet kerak*

1. Kompyuteringiz **internetga ulanganiga** ishonch hosil qiling.
2. Papka ichidagi **`install.bat`** faylini sichqoncha bilan ikki marta bosing.
3. Ochilgan qora oynada kerakli kutubxonalar, lokal AI dvigateli (**Ollama**) va **`qwen2.5:1.5b`** modeli avtomatik yuklab olinadi *(internet tezligiga qarab bir necha daqiqa vaqt oladi)*.
4. Ekranda **`Installation completed successfully`** yozuvi chiqqach, istalgan tugmani bosib oynani yoping.

---

## 3. Dasturni ishga tushirish (`PocketLM.bat`) — *Internetsiz ishlaydi*

1. Endi har safar dasturdan foydalanmoqchi bo‘lganingizda **`PocketLM.bat`** faylini ikki marta bosing.
2. Bir necha soniyadan so‘ng brauzeringizda **`http://127.0.0.1:8000`** sahifasi avtomatik ochiladi.
3. Ishni tugatgach, dasturni yopish uchun ochilib turgan qora server oynasini yoping.

---

## 4. Dasturdan qanday foydalaniladi?

1. **Hujjat yuklash:** Chap panelning pastki qismidagi **Add a document** bo‘limida hujjatga nom bering va **`.txt`**, **`.pdf`** yoki **`.docx`** faylni tanlab yuklang.
2. **Hujjatni tanlash:** Chap ro‘yxatdan kerakli hujjat ustiga bosing.
3. **Savol berish:** O‘ng tarafdagi maydonga savolingizni yozing va yuboring. AI faqat tanlangan hujjat matni asosida javob qaytaradi.

---

## 5. Muhim eslatmalar va tez-tez uchraydigan holatlar

- **Maxfiylik:** Yuklagan fayllaringiz va yozishmalaringiz hech qayerga yuborilmaydi — barcha ma’lumotlar faqat o‘z kompyuteringizda saqlanadi.
- **Skanerlangan PDF:** Agar PDF fayl ichida matn emas, faqat rasm (skan) bo‘lsa, dastur undan matn o‘qiy olmaydi.
- **Birinchi javob kechikishi:** Dastur ochilgandan keyingi birinchi savolda AI modeli xotiraga yuklangani sabab javob 5–15 soniya kechikishi mumkin; keyingi savollar tezroq ishlaydi.
- **Chat tarixi:** Har bir hujjat bo‘yicha yozishmalar brauzer xotirasida saqlanib qoladi, sahifani yangilasangiz ham o‘chib ketmaydi.

---

*Takliflar yoki test jarayonida uchragan xatoliklar bo‘lsa, fikr-mulohazalaringizni yozib qoldiring!*
