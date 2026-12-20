/**
 * Telefone em E.164 (+55...), com a mesma regra do backend (backend/app/telefone.py).
 * Quem decide de verdade na importação é o backend; aqui serve à demonstração e à busca.
 */
export function normalizarTelefone(bruto: string | null | undefined): string | null {
  if (!bruto) return null;
  const texto = bruto.split("@", 1)[0].trim();
  const internacional = texto.startsWith("+");
  const digitos = texto.replace(/\D+/g, "");
  if (!digitos) return null;
  let numero: string;
  if (internacional || (digitos.startsWith("55") && (digitos.length === 12 || digitos.length === 13))) numero = digitos;
  else if (digitos.length === 10 || digitos.length === 11) numero = "55" + digitos;
  else return null;
  if (numero.startsWith("55")) {
    const local = numero.slice(2);
    if ((local.length !== 10 && local.length !== 11) || local[0] === "0") return null;
  }
  if (numero.length < 8 || numero.length > 15) return null;
  return "+" + numero;
}

/** +5524999811020 → +55 24 99981-1020 */
export function telefoneLegivel(e164: string): string {
  const m = /^\+55(\d{2})(\d{4,5})(\d{4})$/.exec(e164);
  return m ? `+55 ${m[1]} ${m[2]}-${m[3]}` : e164;
}
