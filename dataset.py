import os
import pandas as pd

# --- AYARLAR ---
MUTATIONS_FILE = "mutations.txt"      # cBioPortal'dan indirdiğin dosya
SVS_DIR = "."         # SVS alt klasörlerini içeren ana klasörün adı
OUTPUT_CSV = "dataset_labels.csv"     # Çıktı olarak alacağımız etiket dosyası

def create_label_map():
    print("1. cBioPortal verisi okunuyor...")
    # Dosyayı tab boşluklarına göre oku
    df_mut = pd.read_csv(MUTATIONS_FILE, sep='\t')
    
    # SAMPLE_ID'den Hasta ID'sini çıkar (İlk 12 karakter: TCGA-XX-XXXX)
    df_mut['Patient_ID'] = df_mut['SAMPLE_ID'].astype(str).apply(lambda x: x[:12])
    
    # Sınıflandırma: WT (Wild-Type) ise 0, mutasyon kodu varsa 1
    df_mut['Label'] = df_mut['TP53'].apply(lambda x: 0 if x == 'WT' else 1)
    df_mut['Status'] = df_mut['TP53'].apply(lambda x: 'Wild-Type' if x == 'WT' else 'Mutated')
    
    # Aynı hastadan birden fazla satır varsa tekilleştir
    df_mut = df_mut.drop_duplicates(subset=['Patient_ID'])
    
    print(f"2. '{SVS_DIR}' içindeki SVS dosyaları taranıyor (Alt klasörler dahil)...")
    
    svs_data = []
    # os.walk ile tüm alt klasörlerin içine girerek tarama yapıyoruz
    for root, dirs, files in os.walk(SVS_DIR):
        for file in files:
            if file.endswith('.svs'):
                # Patch çıkarma aşamasında kolaylık olsun diye tam dosya yolunu alıyoruz
                full_path = os.path.join(root, file)
                svs_data.append({"filename": file, "filepath": full_path})
    
    if not svs_data:
        print("HATA: Alt klasörlerde hiç .svs dosyası bulunamadı! Klasör adını kontrol et.")
        return

    dataset_info = []
    matched_count = 0
    
    # Bulunan her SVS dosyasını listeyle eşleştir
    for item in svs_data:
        svs_filename = item["filename"]
        svs_filepath = item["filepath"]
        patient_id = svs_filename[:12] # TCGA dosyalarının ilk 12 karakteri hasta ID'sidir
        
        # Bu hasta ID'si cBioPortal listemizde var mı?
        match = df_mut[df_mut['Patient_ID'] == patient_id]
        
        if not match.empty:
            label = match.iloc[0]['Label']
            status = match.iloc[0]['Status']
            dataset_info.append({
                'Patient_ID': patient_id,
                'SVS_Filename': svs_filename,
                'File_Path': svs_filepath, # İleride OpenSlide ile okumak için yol haritası
                'Label': label,
                'Status': status
            })
            matched_count += 1
        else:
            print(f"UYARI: {svs_filename} için cBioPortal listesinde etiket bulunamadı!")
            
    # Sonuçları yeni bir DataFrame yapıp CSV olarak kaydet
    df_final = pd.DataFrame(dataset_info)
    df_final.to_csv(OUTPUT_CSV, index=False)
    
    print("\n--- İŞLEM TAMAMLANDI ---")
    print(f"Toplam {len(svs_data)} SVS dosyası bulundu.")
    print(f"Başarıyla etiketlenen hasta sayısı: {matched_count}")
    
    if matched_count > 0:
        print("\nVeri Seti Sınıf Dağılımı:")
        print(df_final['Status'].value_counts())

if __name__ == "__main__":
    create_label_map()