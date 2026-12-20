/**
 * Marca do painel numa linha só, em dourado, com a tipografia da palavra PROSPECTOR (Archivo 500).
 * 20px (decisão de 20/12/2026). O espaçamento entre letras é 0,5px para caber nos 240px do menu sem quebrar.
 */
export function Marca({ curta = false, className = "" }: { curta?: boolean; className?: string }) {
  if (curta) {
    // no tablet o menu tem 64px: só cabe a forma curta
    return (
      <span title="PROSPECTOR-AXOS" className={`text-xs font-medium tracking-[1px] whitespace-nowrap text-ouro ${className}`}>
        AXOS
      </span>
    );
  }
  return (
    <span className={`text-[20px] leading-tight font-medium tracking-[0.5px] whitespace-nowrap text-ouro ${className}`}>
      PROSPECTOR-AXOS
    </span>
  );
}
