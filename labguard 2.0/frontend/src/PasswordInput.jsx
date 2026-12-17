import { useState } from "react";

// Yazılan şifreyi gösterip gizleyebilen alan. Diğer özellikler input'a aktarılır.
export default function PasswordInput(props) {
  const [visible, setVisible] = useState(false);
  return (
    <span className="password-input">
      <input {...props} type={visible ? "text" : "password"} autoCapitalize="none" spellCheck={false} />
      <button
        type="button"
        aria-label={visible ? "Şifreyi gizle" : "Şifreyi göster"}
        onClick={() => setVisible((old) => !old)}
      >
        {visible ? "Gizle" : "Göster"}
      </button>
    </span>
  );
}
