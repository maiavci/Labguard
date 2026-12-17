// Backend girişi e-posta ile yapıyor. Kullanıcı adı yazılırsa sonuna bu alan adı
// eklenir: calisan7842 -> calisan7842@labguard.local. Tam e-posta da yazılabilir.
const USERNAME_DOMAIN = "labguard.local";

export const toEmail = (username) => {
  const value = username.trim();
  return value.includes("@") ? value : `${value}@${USERNAME_DOMAIN}`;
};

export const toUsername = (email) =>
  email.endsWith(`@${USERNAME_DOMAIN}`) ? email.slice(0, -USERNAME_DOMAIN.length - 1) : email;

export const ROLE_LABELS = { admin: "Yönetici", user: "Görevli" };
