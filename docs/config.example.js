// Salin file ini menjadi config.js  (cp config.example.js config.js)
// lalu isi dengan Project URL + kunci publishable/anon dari Supabase:
//   Supabase Dashboard → Settings → API Keys → Publishable key (sb_publishable_...)
//   Project URL: Settings → General, atau dari URL browser project/<ref>/...
//
// KEAMANAN: anon key memang boleh tampil di frontend GitHub Pages karena
// akses data dilindungi Row Level Security (hanya user login/terautentikasi).
// JANGAN PERNAH mengisi service_role key di file ini — service_role hanya
// untuk .env lokal / Colab / GitHub Actions secrets.
window.BGBANK_CONFIG = {
  SUPABASE_URL: "https://ISI-PROJECT.supabase.co",
  SUPABASE_ANON_KEY: "ISI_ANON_KEY_DI_SINI",
};
