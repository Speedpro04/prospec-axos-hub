"""Quem serve como cliente de cada produto (AGENT.md, seção 3), para a IA filtrar o que a busca trouxe."""

PERFIS: dict[str, str] = {
    "programa_atlas": (
        "Produto: Programa Atlas, histórico de manutenção de embarcações para marinas.\n"
        "Servem: marinas, clubes náuticos e iates clubes que guardam ou recebem barcos (melhor ainda se "
        "recebem barcos acima de 45 pés), garagens náuticas e operadores náuticos.\n"
        "Não servem: restaurantes, bares, hotéis e pousadas sem marina própria, lojas de pesca ou de "
        "artigos náuticos, escolas de natação, salões, clínicas ou qualquer negócio que só tenha "
        "\"Marina\" no nome (nome de pessoa), condomínios residenciais sem atividade náutica."
    ),
    "axos_relatorios": (
        "Produto: Axos Relatórios, relatórios técnicos de inspeção para inspetores e empresas de inspeção.\n"
        "Servem: empresas e profissionais de ensaios não destrutivos (END: ultrassom, líquido penetrante, "
        "partículas magnéticas, radiografia industrial), inspeção de solda, de caldeiras, de vasos de "
        "pressão, de tanques, de dutos e de equipamentos industriais (NR-13), e laboratórios de ensaios "
        "de materiais.\n"
        "Não servem: vistoria de veículos, inspeção predial ou residencial para compra e venda, "
        "laboratórios de análises clínicas, ultrassom médico e clínicas de imagem, oficinas mecânicas, "
        "lojas de solda e de ferramentas, escolas e cursos."
    ),
}
