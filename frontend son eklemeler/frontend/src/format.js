export const formatTime = (iso) =>
  new Date(iso).toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "medium" });
