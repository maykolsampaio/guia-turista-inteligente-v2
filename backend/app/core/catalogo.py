"""Catálogo Curado de Destinos Turísticos e Estabelecimentos Regionais.

Isolamento de dados estáticos para garantir o Princípio da Responsabilidade Única (SRP).
"""

from __future__ import annotations

from typing import Any

# Catálogo Curado de Destinos: Descrição Narrativa, Paradas Culturais e Polo Gastronômico
CATALOGO_DESTINOS: dict[str, dict[str, Any]] = {
    "Teresina": {
        "descricao": (
            "Conhecida carinhosamente como a 'Cidade Verde', Teresina é a única capital do Nordeste "
            "que não se situa no litoral, erguendo-se harmoniosamente entre as águas dos rios Parnaíba e Poti. "
            "Fundada em 1852 como a primeira capital planejada do Brasil, a cidade encanta pela rica tradição do "
            "artesanato em cerâmica no bairro Poti Velho, pelos seus amplos parques arborizados e por uma atmosfera "
            "vibrante e acolhedora que celebra a cultura piauiense em cada esquina.\n\n"
            "Com um entardecer espetacular visto da Ponte Estaiada e o fenômeno das águas no Encontro dos Rios, "
            "a capital combina monumentos históricos imponentes, como a Igreja São Benedito e o Palácio de Karnak, "
            "com uma culinária farta e autêntica de Maria Isabel, capote e doces caseiros da terra."
        ),
        "atrativos": [
            "Encontro dos Rios Parnaíba e Poti",
            "Ponte Estaiada João Isidoro França & Mirante Panorâmico",
            "Complexo Cultural & Polo Cerâmico do Poti Velho",
            "Parque Ambiental Potycabana",
            "Igreja Matriz São Benedito & Centro Cívico",
            "Palácio de Karnak & Jardins de Burle Marx",
        ],
        "gastronomia": [
            "Restaurante Flutuante do Encontro dos Rios (Peixada & Cajuína)",
            "Favorito Cozinha Típica & Contemporânea",
            "Pizzaria Super Pizza Poti Velho",
            "Lanchonete Café do Mercado Central (Cuscuz & Carne de Sol)",
            "Doceria e Sorveteria O Grito da Noite",
            "Restaurante Coco Bambu Teresina",
        ],
    },
    "Parnaíba": {
        "descricao": (
            "Segunda maior cidade do Piauí e portal de entrada para o majestoso Delta das Américas, "
            "Parnaíba é um tesouro que mescla história colonial, ventos constantes e natureza exuberante. "
            "O histórico Porto das Barcas preserva casarões e armazéns do século XIX às margens do Rio Igaraçu, "
            "testemunhando os tempos áureos do comércio fluvial e do ciclo da carnaúba na região.\n\n"
            "Banhada pelo mar aberto na Praia da Pedra do Sal e pelas águas doces e mornas da Lagoa do Portinho, "
            "a cidade proporciona uma experiência sensorial única com passeios de barco pelos igarapés, dunas "
            "móveis e uma gastronomia costeira famosa pela caranguejada e peixes frescos."
        ),
        "atrativos": [
            "Porto das Barcas & Centro Histórico Colonial",
            "Delta do Rio Parnaíba & Igarapés",
            "Lagoa do Portinho & Dunas Naturais",
            "Praia da Pedra do Sal & Farol",
            "Catedral de Nossa Senhora da Graça",
        ],
        "gastronomia": [
            "Restaurante Mangata Lounge & Frutos do Mar",
            "Pizzaria Bella Itália Parnaíba",
            "Caranguejo & Cia Beira-Rio",
            "Lanchonete Quiosque do Porto das Barcas",
            "Sorveteria Araújo Artesanal",
        ],
    },
    "Luís Correia": {
        "descricao": (
            "Principal balneário litorâneo do estado do Piauí, Luís Correia destaca-se por sua extensa "
            "faixa de areia clara, mar de águas mornas e ventos constantes que tornam a região uma das capitais "
            "nacionais do kitesurf e dos esportes a vela.\n\n"
            "Da badalada Praia de Atalaia ao sossego rústico e paradisíaco da Praia de Macapá e da Praia do Coqueiro, "
            "a cidade oferece um refúgio acolhedor com barracas de praia tradicionais, o famoso monumento ecológico "
            "da Árvore Penteada e um pôr do sol inesquecível sobre o mar."
        ),
        "atrativos": [
            "Praia de Atalaia & Calçadão Litorâneo",
            "Praia do Coqueiro & Piscinas Naturais",
            "Praia de Macapá & Foz dos Ventos",
            "Monumento Natural da Árvore Penteada",
            "Praia Peito de Moça",
        ],
        "gastronomia": [
            "Restaurante e Lounge Bobz Macapá",
            "Bar e Restaurante O Alemão (Coqueiro)",
            "Pizzaria Ponto do Coqueiro",
            "Barraca de Praia Atalaia Tropical",
            "Lanchonete & Pastelaria Pastel & Mar",
        ],
    },
    "Piripiri": {
        "descricao": (
            "Dinâmico polo do norte piauiense e terra do humor e da hospitalidade, Piripiri é o principal ponto de "
            "apoio e acolhimento para os exploradores do Parque Nacional de Sete Cidades. A cidade é abraçada por "
            "serras amenas e pelo bucólico Açude Caldeirão, um dos principais cartões-postais da região.\n\n"
            "Com uma vida urbana acolhedora, centro comercial tradicional e rica culinária sertaneja, a cidade "
            "oferece passeios náuticos, feiras de artesanato e a tranquilidade característica do interior do Piauí."
        ),
        "atrativos": [
            "Açude Caldeirão & Complexo do Sangradouro",
            "Igreja Matriz de Nossa Senhora dos Remédios",
            "Parque Nacional de Sete Cidades (Portal Piripiri)",
            "Museu Histórico Municipal de Piripiri",
            "Praça das Flores & Centro Cultural",
        ],
        "gastronomia": [
            "Restaurante e Churrascaria Água Doce",
            "Pizzaria & Hamburgueria Varanda Gourmet",
            "Quiosque O Sossego no Açude Caldeirão",
            "Lanchonete Central Dog & Sucos Naturais",
            "Cantina da Nena - Almoço Regional",
        ],
    },
    "Pedro II": {
        "descricao": (
            "Aclamada como a 'Suíça Piauiense' e a Capital Nacional da Opala Nobre, Pedro II encanta por seu clima "
            "serrano agradável, casario colonial preservado do século XIX e exuberantes cachoeiras de águas límpidas "
            "em meio à vegetação de altitude.\n\n"
            "Sede do renomado Festival de Inverno, a cidade atrai viajantes do mundo inteiro em busca de joias "
            "lapidadas em opala, tapeçarias artesanais tecidas em teares manuais e vistas deslumbrantes como a do "
            "Mirante do Gritador sobre o cânion."
        ),
        "atrativos": [
            "Mirante do Gritador & Vista da Serra dos Matões",
            "Minas de Opala & Oficinas de Lapidação Tradicional",
            "Cachoeira do Salto Liso",
            "Centro Histórico Colonial & Solar do Mirante",
            "Museu Municipal da Opala",
        ],
        "gastronomia": [
            "Restaurante e Bistrô Villa dos Ventos",
            "Pizzaria & Trattoria da Serra",
            "Lanchonete e Creperia da Praça da Matriz",
            "Café Colonial Ponto de Encontro da Serra",
            "Empório da Tapioca & Doces Típicos de Pedro II",
        ],
    },
    "São Raimundo Nonato": {
        "descricao": (
            "Berço da presença humana nas Américas e Patrimônio Cultural e Natural da Humanidade pela UNESCO, "
            "São Raimundo Nonato é a guardiã do Parque Nacional Serra da Capivara, que abriga mais de mil sítios "
            "arqueológicos com pinturas rupestres milenares.\n\n"
            "Cercada por monumentos geológicos imponentes de arenito, como a emblemática Pedra Furada, e museus "
            "arquitetônicos de nível internacional como o Museu da Natureza e o Museu do Homem Americano, a cidade "
            "oferece uma imersão profunda na pré-história e na beleza rústica da caatinga."
        ),
        "atrativos": [
            "Parque Nacional Serra da Capivara & Trilha das Pinturas",
            "Monumento Geológico da Pedra Furada",
            "Museu da Natureza (Design Espiral de Vanguarda)",
            "Museu do Homem Americano",
            "Circuito do Desfiladeiro da Capivara",
        ],
        "gastronomia": [
            "Restaurante Tradição Capivara (Cordeiro & Bode na Brasa)",
            "Pizzaria Forno a Lenha Serra Viva",
            "Lanchonete e Café da Caatinga",
            "Restaurante Sabores do Sertão Arqueológico",
            "Hamburgueria Artesanal da Serra",
        ],
    },
    "Barra Grande": {
        "descricao": (
            "Vilarejo costeiro de ruas de areia e atmosfera descontraída em Cajueiro da Praia, Barra Grande "
            "conquistou projeção internacional como a meca do kitesurf devido aos ventos alísios perfeitos e águas calmas.\n\n"
            "Com pousadas de charme ecológicas, restaurantes de alta gastronomia que fundem receitas locais com "
            "toques internacionais e o passeio ecológico para observação dos cavalos-marinhos no estuário do Rio Camurupim, "
            "o destino é sinônimo de preservação e sofisticação rústica."
        ),
        "atrativos": [
            "Praia de Barra Grande & Bancos de Areia",
            "Santuário Ecológico dos Cavalos-Marinhos no Manguezal",
            "Praia de Sardim & Piscinas Naturais",
            "Foz do Rio Camurupim ao Entardecer",
            "Vila Rústica & Artesanato em Taboa",
        ],
        "gastronomia": [
            "Restaurante Manga Rosa Barra Grande",
            "La Pizza della Nonna BG",
            "Bar da Praia & Kitesurf Beach Lounge",
            "Lanchonete Açaí & Tapioca Nativa",
            "Café do Sol Bistrô & Creperia",
        ],
    },
    "Ubajara": {
        "descricao": (
            "Localizada no topo da Serra da Ibiapaba, no Ceará, Ubajara é famosa por seu clima fresco de montanha, "
            "vegetação exuberante de mata atlântica serrana e pelo Parque Nacional de Ubajara, que preserva cavernas "
            "calcárias com impressionantes estalactites e estalagmites formadas ao longo de milhões de anos.\n\n"
            "O passeio de teleférico panorâmico que desce a encosta da serra até a Gruta de Ubajara e as trilhas "
            "ecológicas com cachoeiras fazem da cidade um dos melhores refúgios de ecoturismo do Nordeste."
        ),
        "atrativos": [
            "Parque Nacional de Ubajara & Teleférico Panorâmico",
            "Gruta de Ubajara & Galerias Pré-Históricas",
            "Cachoeira do Boi Morto & Trilha dos Saltos",
            "Mirante da Gameleira & Vista da Ibiapaba",
            "Trilha Ecológica do Araticum",
        ],
        "gastronomia": [
            "Restaurante O Murici da Serra",
            "Pizzaria Serrana Ubajara",
            "Café com Vista do Mirante",
            "Lanchonete Delícias da Ibiapaba",
            "Churrascaria O Garimpo Serrano",
        ],
    },
    "Jericoacoara": {
        "descricao": (
            "Eleita repetidas vezes entre as praias mais bonitas do planeta, Jericoacoara (ou simplesmente Jeri) "
            "é uma vila mística encravada em um parque nacional protegido entre dunas móveis monumentais e o Oceano Atlântico.\n\n"
            "Famosa pelo ritual diário de subir a Duna do Pôr do Sol para assistir ao astro-rei mergulhar nas águas, "
            "pelas redes estendidas nas águas cristalinas da Lagoa do Paraíso e pela vida noturna animada em ruas de areia "
            "sem postes de luz, Jeri oferece uma experiência de liberdade e conexão mágica com a natureza."
        ),
        "atrativos": [
            "Duna do Pôr do Sol & Praia Principal",
            "Arco de Rocha da Pedra Furada",
            "Lagoa do Paraíso & Lagoa Azul",
            "Tatajuba & Passeio de Buggy pelas Dunas",
            "Área de Proteção Ambiental das Dunas de Jericoacoara",
        ],
        "gastronomia": [
            "Restaurante Pimenta Verde Jeri",
            "Pizzaria Serafim Forno a Lenha",
            "Alchymist Beach Club Lagoa do Paraíso",
            "Lanchonete Naturalmente Crepes & Açaí",
            "Sorveteria Gelato & Grano Artesanal",
        ],
    },
    "Fortaleza": {
        "descricao": (
            "Metrópole pulsante e acolhedora, Fortaleza combina quilômetros de orla marítima movimentada, "
            "cultura jangadeira e rica vida noturna com um expressivo patrimônio histórico e artístico.\n\n"
            "A Praia do Futuro com suas mega-barracas de praia e a famosa caranguejada de quinta-feira, a feirinha "
            "de artesanato na Beira-Mar e o Centro Dragão do Mar de Arte e Cultura compõem o charme vibrante da capital cearense."
        ),
        "atrativos": [
            "Praia do Futuro & Complexo de Mega-Barracas",
            "Mercado Central de Fortaleza (Rendas & Castanhas)",
            "Centro Dragão do Mar de Arte e Cultura & Planetário",
            "Avenida Beira-Mar & Feirinha Tradicional",
            "Parque Ecológico do Rio Cocó",
        ],
        "gastronomia": [
            "Chico do Caranguejo Praia do Futuro",
            "Pizzaria Vignoli Fortaleza (Massa Fina Crocante)",
            "Restaurante Coco Bambu Meireles",
            "Lanchonete Café do Mercado Central",
            "Sorveteria 50 Sabores Beira-Mar",
        ],
    },
    "Barreirinhas": {
        "descricao": (
            "Principal porta de entrada para o Parque Nacional dos Lençóis Maranhenses, Barreirinhas é cortada pelas "
            "águas calmas do Rio Preguiças e cercada por um infinito deserto de dunas de areia branca pontuado por "
            "lagoas de água doce azul-turquesa e verde-esmeralda.\n\n"
            "Os passeios em veículos 4x4 pelo Circuito Lagoa Azul e Lagoa Bonita, combinados com a navegação em voadeiras "
            "até o Farol de Mandacaru e a praia deserta de Caburé, tornam a estadia uma expedição inesquecível."
        ),
        "atrativos": [
            "Circuito Lagoa Azul & Lagoa Bonita (Lençóis Maranhenses)",
            "Passeio Fluvial de Voadeira pelo Rio Preguiças",
            "Farol Preguiças & Vila de Mandacaru",
            "Vila e Praias de Atins",
            "Península de Caburé entre Rio e Mar",
        ],
        "gastronomia": [
            "Restaurante O Bambu Beira-Rio",
            "Pizzaria La Terrazza Barreirinhas",
            "Restaurante da Luzia (Camarão Grelhado em Canto do Atins)",
            "Lanchonete Preguiças Bar & Petiscos",
            "Quiosque do Pescador Caburé",
        ],
    },
    "São Luís": {
        "descricao": (
            "Conhecida como a 'Ilha do Amor' e a Capital Nacional do Reggae, São Luís possui o maior acervo arquitetônico "
            "colonial de casarões com azulejaria portuguesa da América Latina, tombado como Patrimônio Mundial pela UNESCO.\n\n"
            "Margeada pelo mar e com uma rica manifestação folclórica que culmina no vibrante Bumba Meu Boi, a capital maranhense "
            "oferece uma gastronomia singular com o tradicional arroz de cuxá, torta de camarão e o doce sabor do guaraná Jesus."
        ),
        "atrativos": [
            "Centro Histórico & Bairro do Reviver",
            "Palácio dos Leões & Sede do Governo",
            "Praia do Calhau & Calçadão Litorâneo",
            "Casa das Tulhas & Mercado de Especiarias",
            "Teatro Arthur Azevedo",
        ],
        "gastronomia": [
            "Restaurante Senac Centro Histórico (Arroz de Cuxá)",
            "Restaurante Cabana do Sol Calhau",
            "Pizzaria Vignoli São Luís",
            "Lanchonete e Pastelaria Casa das Tulhas",
            "Sorveteria Coco Real Tradicional",
        ],
    },
    "Salvador": {
        "descricao": (
            "Primeira capital do Brasil e coração cultural pulsante da Bahia, Salvador é um espetáculo de cores, "
            "ritmos afro-brasileiros, espiritualidade e gastronomia inconfundível.\n\n"
            "Do casario barroco do Pelourinho à vista panorâmica da Baía de Todos os Santos pelo Elevador Lacerda, "
            "passando pelo pôr do sol no Farol da Barra e as fitinhas da Colina Sagrada do Bonfim, a cidade oferece "
            "uma imersão inesquecível em ancestralidade e calor humano."
        ),
        "atrativos": [
            "Pelourinho & Centro Histórico Colonial",
            "Elevador Lacerda & Mercado Modelo",
            "Farol da Barra & Praia do Farol",
            "Igreja e Convento de São Francisco (Ouro Barroco)",
            "Igreja Nosso Senhor do Bonfim & Colina Sagrada",
        ],
        "gastronomia": [
            "Restaurante Casa de Tereza Rio Vermelho",
            "Acarajé da Dinha no Largo de Santana",
            "Restaurante Escola Senac Pelourinho (Buffet Baiano)",
            "Sorveteria da Ribeira Tradicional",
            "Cantina da Lua Terreiro de Jesus",
        ],
    },
    "Rio de Janeiro": {
        "descricao": (
            "Aclamada mundialmente como a 'Cidade Maravilhosa', o Rio de Janeiro funde de maneira ímpar natureza "
            "monumental e efervescência urbana entre o mar azul-turquesa e montanhas cobertas pela Mata Atlântica.\n\n"
            "Com cartões-postais reverenciados como o Cristo Redentor no Corcovado, o Pão de Açúcar, a famosa orla de "
            "Copacabana e Ipanema e os centenários cafés e ateliês de Santa Teresa, o destino é pura celebração da vida."
        ),
        "atrativos": [
            "Cristo Redentor & Corcovado",
            "Pão de Açúcar & Bondinho Aéreo",
            "Praias de Copacabana & Ipanema",
            "Jardim Botânico do Rio de Janeiro",
            "Museu do Amanhã & Boulevard Olímpico",
        ],
        "gastronomia": [
            "Confeitaria Colombo Tradicional Centro",
            "Bar Garota de Ipanema Vinicius de Moraes",
            "Churrascaria Palace Copacabana",
            "Bar do Mineiro Santa Teresa (Feijoada)",
            "Restaurante Cervantes Copacabana (Sanduíches)",
        ],
    },
    "São Paulo": {
        "descricao": (
            "Maior metrópole da América Latina e capital gastronômica do hemisfério sul, São Paulo fascina pela sua "
            "energia inesgotável, multiculturalidade vibrante e vanguarda cultural ininterrupta.\n\n"
            "Da emblemática Avenida Paulista com o MASP ao refúgio verde do Parque Ibirapuera, da rica herança oriental "
            "da Liberdade aos bairros de tradição italiana como o Bixiga, a cidade respira arte, negócios e diversidade."
        ),
        "atrativos": [
            "Avenida Paulista & Museu de Arte de São Paulo (MASP)",
            "Parque Ibirapuera & Oca Niemeyer",
            "Bairro da Liberdade & Feira Oriental",
            "Pinacoteca de São Paulo & Estação da Luz",
            "Mercado Municipal Paulistano (Mercadão)",
        ],
        "gastronomia": [
            "Restaurante Mocotó Vila Medeiros",
            "Cantina Famiglia Mancini Bixiga",
            "A Casa do Porco Centro Histórico",
            "Box do Sanduíche de Mortadela & Pastel do Mercadão",
            "Sorveteria Bacio di Latte Jardins",
        ],
    },
    "Belo Horizonte": {
        "descricao": (
            "Cercada pelas montanhas da Serra do Curral, Belo Horizonte alia o ritmo acolhedor da hospitalidade mineira "
            "com modernidade planejada, riqueza arquitetônica modernista e a justa fama de Capital Nacional dos Botecos.\n\n"
            "O Conjunto Arquitetônico da Pampulha, projetado por Oscar Niemeyer e Patrimônio Mundial pela UNESCO, e a vibrante "
            "vida cultural da Praça da Liberdade convidam a um roteiro repleto de sabor, arte e conversas sem pressa."
        ),
        "atrativos": [
            "Conjunto Arquitetônico da Pampulha & Lagoa",
            "Praça da Liberdade & Circuito Cultural dos Museus",
            "Mercado Central de Belo Horizonte",
            "Mirante das Mangabeiras & Serra do Curral",
            "Parque Municipal Américo Renné Giannetti",
        ],
        "gastronomia": [
            "Bar da Lora no Mercado Central (Fígado com Jiló)",
            "Restaurante Xapuri Pampulha (Fogão a Lenha)",
            "Restaurante Dona Lucinha Savassi",
            "Cantina do Lucas Edifício Maletta",
            "Bolão de Santa Tereza (Espaguete & Boemia)",
        ],
    },
    "Recife": {
        "descricao": (
            "Cortada pelos rios Capibaribe e Beberibe e ligada por pontes históricas, a 'Veneza Brasileira' é o berço do "
            "frevo, do maracatu e de uma das culturas populares mais ricas e apaixonantes do Brasil.\n\n"
            "Do casario restaurado do Recife Antigo às ladeiras históricas e coloniais da vizinha Olinda, a capital pernambucana "
            "oferece centros culturais de primeira linha como o Instituto Ricardo Brennand e uma culinária farta de mar e sertão."
        ),
        "atrativos": [
            "Praça do Marco Zero & Recife Antigo",
            "Instituto Ricardo Brennand & Museu das Armas",
            "Centro Histórico de Olinda & Alto da Sé",
            "Praia de Boa Viagem & Calçadão",
            "Embaixada dos Bonecos Gigantes",
        ],
        "gastronomia": [
            "Restaurante Leite Tradicional Centro",
            "Restaurante Parraxaxá Boa Viagem",
            "Bargaço Frutos do Mar Pina",
            "Oficina do Sabor Olinda (Abóbora com Frutos do Mar)",
            "Bar do Cuscuz Boa Viagem",
        ],
    },
    "Curitiba": {
        "descricao": (
            "Referência nacional em sustentabilidade, mobilidade urbana e qualidade de vida, Curitiba encanta pelos seus "
            "inúmeros parques preservados, bosques de araucárias e marcante influência dos imigrantes europeus.\n\n"
            "A famosa estufa de ferro e vidro do Jardim Botânico, a arrojada Ópera de Arame, o Museu Oscar Niemeyer (MON) e a "
            "tradicional gastronomia italiana de Santa Felicidade compõem um destino elegante, limpo e fascinante."
        ),
        "atrativos": [
            "Jardim Botânico de Curitiba & Estufa de Vidro",
            "Ópera de Arame & Parque das Pedreiras",
            "Museu Oscar Niemeyer (MON / Olho)",
            "Parque Barigui & Bosque do Papa",
            "Centro Histórico & Feira do Largo da Ordem",
        ],
        "gastronomia": [
            "Restaurante Madalosso Santa Felicidade",
            "Bar do Alemão Largo da Ordem (Submarino & Carne de Onça)",
            "Churrascaria Batel Grill Tradicional",
            "Forneria Copacabana Batel",
            "Café do Solar do Rosário Centro Histórico",
        ],
    },
    "Gramado": {
        "descricao": (
            "Principal joia turística da Serra Gaúcha, Gramado transporta o viajante a um cenário alpino de arquitetura "
            "enxaimel, hortênsias coloridas, ruas impecavelmente limpas e clima de montanha acolhedor.\n\n"
            "Com atrações consagradas para todas as idades, como o Lago Negro, os parques temáticos pioneiros e a Rua Coberta, "
            "a cidade é um verdadeiro paraíso gastronômico famoso pelos fondues, cafés coloniais e chocolates artesanais."
        ),
        "atrativos": [
            "Rua Coberta & Palácio dos Festivais",
            "Lago Negro & Bosques de Pinheiros",
            "Mini Mundo Parque Temático",
            "Snowland Parque de Neve Indoor",
            "Praça das Etnias & Fornos de Pão Coloniais",
        ],
        "gastronomia": [
            "Cantina Pastasciutta Centro",
            "Belle du Valais Restaurante Suíço & Fondue",
            "Casa da Velha Bruxa Chocolates & Waffles",
            "Churrascaria Garfo e Bombacha Gaúcha",
            "Josephina Café e Bistrô",
        ],
    },
    "Brasília": {
        "descricao": (
            "Capital federal e obra-prima do modernismo mundial desenhada por Lúcio Costa e Oscar Niemeyer, Brasília é a "
            "única cidade construída no século XX tombada como Patrimônio Cultural da Humanidade pela UNESCO.\n\n"
            "Seus monumentos cívicos monumentais, o céu azul infinito do Planalto Central, a orla revitalizada do Lago Paranoá "
            "e uma cena gastronômica cosmopolita repleta de chefs premiados fazem da capital um destino arquitetônico incomparável."
        ),
        "atrativos": [
            "Catedral Metropolitana de Brasília",
            "Praça dos Três Poderes & Congresso Nacional",
            "Memorial JK & Eixo Monumental",
            "Pontão do Lago Sul & Orla do Paranoá",
            "Parque da Cidade Sarah Kubitschek",
        ],
        "gastronomia": [
            "Restaurante Mangai Brasília Beira-Lago",
            "Coco Bambu Lago Sul & Frutos do Mar",
            "Feitiço das Artes Asa Norte",
            "Bar Beirute Asa Sul Tradicional",
            "Café e Pâtisserie Daniel Briand Asa Norte",
        ],
    },
    "Natal": {
        "descricao": (
            "Conhecida como a 'Cidade do Sol' por seus mais de trezentos dias anuais de luminosidade, Natal é abraçada por "
            "dunas douradas de areia, mar de águas mornas e o ar mais puro das Américas.\n\n"
            "Do cartão-postal do Morro do Careca na Praia de Ponta Negra aos passeios de buggy pelas dunas de Genipabu e "
            "ao histórico Forte dos Reis Magos, a capital potiguar oferece praias deslumbrantes e culinária sertaneja e litorânea."
        ),
        "atrativos": [
            "Praia de Ponta Negra & Morro do Careca",
            "Forte dos Reis Magos & Foz do Rio Potengi",
            "Maior Cajueiro do Mundo em Pirangi",
            "Dunas de Genipabu & Lagoa de Pitangui",
            "Parque das Dunas & Bosque dos Namorados",
        ],
        "gastronomia": [
            "Restaurante Camarões Potiguar Ponta Negra",
            "Restaurante Mangai Natal (Comida Nordestina)",
            "Tábua de Carne Via Costeira",
            "Bar do Caranguejo Ponta Negra",
            "Casa de Taipa Tapiocaria & Cuscuz",
        ],
    },
    "Florianópolis": {
        "descricao": (
            "Famosa como a 'Ilha da Magia', Florianópolis une mais de quarenta praias de águas límpidas, vilarejos históricos "
            "de colonização açoriana e uma moderna infraestrutura urbana entre morros verdes e lagoas naturais.\n\n"
            "Da badalação e esportes náuticos na Praia Mole e Joaquina à tranquilidade rústica de Santo Antônio de Lisboa e "
            "Ribeirão da Ilha — maior produtora nacional de ostras frescas —, a capital catarinense encanta a todos."
        ),
        "atrativos": [
            "Praia da Joaquina & Dunas Naturais",
            "Centro Histórico & Mercado Público de Florianópolis",
            "Vila Açoriana de Santo Antônio de Lisboa",
            "Lagoa da Conceição & Centrinho da Lagoa",
            "Mirante do Morro da Cruz",
        ],
        "gastronomia": [
            "Restaurante Ostradamus Ribeirão da Ilha",
            "Bate Ponto Frutos do Mar Santo Antônio",
            "Box 32 no Mercado Público Central",
            "Bar do Arante Pântano do Sul",
            "Café Ristretto Centrinho da Lagoa",
        ],
    },
    "Ouro Preto": {
        "descricao": (
            "Monumento vivo do ciclo do ouro e primeiro sítio brasileiro declarado Patrimônio Mundial pela UNESCO, "
            "Ouro Preto preserva o mais expressivo conjunto de arquitetura barroca e rococó do continente.\n\n"
            "Caminhar por suas ladeiras de pedra-sabão entre casarios coloniais, igrejas adornadas com as obras de Aleijadinho "
            "e antigas minas de ouro subterrâneas é uma viagem emocionante pela história e identidade do Brasil."
        ),
        "atrativos": [
            "Praça Tiradentes & Museu da Inconfidência",
            "Igreja São Francisco de Assis (Obras de Aleijadinho)",
            "Mina da Passagem & Túneis Subterrâneos",
            "Museu Casa dos Contos Colonial",
            "Mirante do Morro São Sebastião",
        ],
        "gastronomia": [
            "Restaurante Bené da Flauta Centro Histórico",
            "O Passo Pizza Jazz Colonial",
            "Restaurante Chafariz Comida Mineira Tradicional",
            "Café Geraes & Bistrô da Ladeira",
            "Doçaria Tradicional de Ouro Preto",
        ],
    },
    "Foz do Iguaçu": {
        "descricao": (
            "Ponto de encontro entre Brasil, Argentina e Paraguai, Foz do Iguaçu abriga uma das Sete Maravilhas Naturais "
            "do Mundo: as monumentais Cataratas do Iguaçu no coração de um parque nacional de exuberante biodiversidade.\n\n"
            "Além do espetáculo estrondoso das quedas d'água na Garganta do Diabo, a cidade destaca-se pela colossal Usina de "
            "Itaipu, pelo Parque das Aves e por uma fascinante fusão multicultural com expressivas comunidades árabe e asiática."
        ),
        "atrativos": [
            "Parque Nacional do Iguaçu & Cataratas das Três Fronteiras",
            "Parque das Aves & Viveiros de Imersão",
            "Usina Hidrelétrica de Itaipu Binacional",
            "Marco das Três Fronteiras & Pôr do Sol",
            "Templo Budista Chen Tien",
        ],
        "gastronomia": [
            "Churrascaria Rafain Show Tradicional",
            "Restaurante Porto Canoas (Vista das Cataratas)",
            "Restaurante Noite Italiana Bella Italia",
            "Castelo Libanês Cozinha Árabe Autêntica",
            "Trapiche Restaurante Frutos do Mar",
        ],
    },
}

# Expande o catálogo com chaves em minúsculas e slugs para permitir buscas diretas e normalizadas
_EXTRAS = {}
for _chave, _dados in CATALOGO_DESTINOS.items():
    _lower = _chave.lower()
    _EXTRAS[_lower] = _dados
    _slug = (
        _lower.replace("á", "a")
        .replace("í", "i")
        .replace("é", "e")
        .replace("ã", "a")
        .replace("õ", "o")
        .replace("ú", "u")
        .replace("ç", "c")
        .replace(" ", "")
    )
    _EXTRAS[_slug] = _dados
CATALOGO_DESTINOS.update(_EXTRAS)


class DestinoCurado(dict):
    """Estrutura híbrida que se comporta como dict (para inspeção) e como tupla ao desempacotar."""

    def __iter__(self):
        return iter(
            (
                self.get("descricao", ""),
                self.get("atrativos", []),
                self.get("gastronomia", []),
            )
        )

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return (
                self.get("descricao", ""),
                self.get("atrativos", []),
                self.get("gastronomia", []),
            )[key]
        return super().__getitem__(key)


def obter_dados_destino_curado(
    cidade: str,
) -> DestinoCurado | None:
    """Recupera a descrição, atrativos e gastronomia do catálogo curado ou None se desconhecido."""
    nome_limpo = cidade.strip()
    nome_lower = nome_limpo.lower()
    nome_slug = (
        nome_lower.replace("á", "a")
        .replace("í", "i")
        .replace("é", "e")
        .replace("ã", "a")
        .replace("õ", "o")
        .replace("ú", "u")
        .replace("ç", "c")
        .replace(" ", "")
    )

    # 1. Busca direta por chave
    if nome_slug in CATALOGO_DESTINOS:
        dados = CATALOGO_DESTINOS[nome_slug]
        return DestinoCurado(
            nome=nome_limpo.title(),
            descricao=dados["descricao"],
            atrativos=dados["atrativos"],
            gastronomia=dados["gastronomia"],
        )

    # 2. Busca por substring nas cidades originais cadastradas
    for chave, dados in CATALOGO_DESTINOS.items():
        if (
            chave.lower() == nome_lower
            or chave.lower() in nome_lower
            or nome_lower in chave.lower()
        ):
            return DestinoCurado(
                nome=chave if len(chave) < 30 and not chave.islower() else nome_limpo.title(),
                descricao=dados["descricao"],
                atrativos=dados["atrativos"],
                gastronomia=dados["gastronomia"],
            )

    return None


def gerar_fallback_destino(cidade: str) -> tuple[str, list[str], list[str]]:
    """Gera dados contextuais inteligentes para destinos não catalogados sem estabelecimentos fictícios."""
    nome_limpo = cidade.strip().title()
    descricao = (
        f"{nome_limpo} é um destino acolhedor e repleto de particularidades culturais e históricas. "
        f"Com um ambiente receptivo e paisagens características da sua região, o município oferece aos visitantes "
        f"a oportunidade de vivenciar a hospitalidade brasileira e explorar tradições locais autênticas.\n\n"
        f"O destino convida a momentos de descoberta em seus pontos de encontro comunitários, praças arborizadas, "
        f"centros culturais e mercados tradicionais, onde aromas e sabores regionais revelam a identidade da cidade."
    )
    atrativos = [
        f"Centro Histórico e Praça Central de {nome_limpo}",
        f"Igreja Matriz e Patrimônio Cultural de {nome_limpo}",
        f"Parque Municipal e Áreas Verdes de {nome_limpo}",
        f"Mercado Público e Feira de Artesanato Regional de {nome_limpo}",
    ]
    gastronomia = [
        f"Polo Gastronômico do Centro Histórico (Culinária Típica de {nome_limpo})",
        f"Mercado Municipal de {nome_limpo} (Petiscos, Cafés e Sabores Tradicionais)",
        "Restaurantes Tradicionais de Comida Caseira e Fogão a Lenha da Região",
        "Cafeterias e Docerias Artesanais Tradicionais da Cidade",
    ]
    return descricao, atrativos, gastronomia
