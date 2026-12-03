# F1-08 — Validação CNEFE 2022

Execução DEV, lote `5`. Acesso ao arquivo em 2026-12-03.
Fonte: [IBGE CNEFE 2022](https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/Municipio/35_SP/3548906_SAO_CARLOS.zip) — IBGE, Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE), Censo Demográfico 2022.
Licença do conjunto: **não verificada** na revisão F0-07; acesso ao diretório oficial confirmado.
SHA-256 `b354188209c219ce1a1d14daf93b88047118167de3f45737c34428b30f6a9ace`, 3,169,010 bytes; 143,200 registros CNEFE com coordenadas válidas.
Estabelecimentos ativos em São Carlos: 41,505.

## Resultado por nível

| Nível | Estabelecimentos |
|---|---:|
| `cep` | 7,964 |
| `logradouro_cep` | 6,390 |
| `nao_localizado` | 818 |
| `numero_exato` | 26,333 |

Tempo: 78.877 s; pico RSS: 323,137,536 bytes; espaço livre: 21,871,570,944 bytes.

## Sanidade territorial

Contagem fora do polígono: não calculada. Não há polígono municipal IBGE local no banco/configuração; não foi substituído por uma caixa aproximada.

## Precisão CNEFE

`NV_GEO_COORD`: 1=coordenada original; 2=coordenada modificada para apartamentos; 3=estimada; 4=face de quadra; 5=localidade; 6=setor censitário ([IBGE, Nota Metodológica n. 04, quadro 1](https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102091.pdf#page=20)).

Casamentos exatos sem empate e NV 1–2 foram marcados confirmados; os demais pontos, prováveis.

## Amostra fixa (seed 108)

CNPJ aparece mascarado; validar visualmente sem geocodificador externo.

| Nível | CNPJ mascarado | Endereço | Bairro | CEP | Latitude | Longitude |
|---|---|---|---|---|---:|---:|
| numero_exato | 48801024****** | RUA JORGE TIBIRICA 70 | JARDIM CENTENARIO | 13564110 | -22.000019 | -47.906232 |
| numero_exato | 19267953****** | RUA PEDRO FERNANDES ALONSO 319 | PARQUE SANTA FELICIA JARDIM | 13562380 | -22.003776 | -47.913345 |
| numero_exato | 27139523****** | RUA FRANCISCO ZAVAGLIA 385 | JARDIM CARDINALLI | 13569590 | -22.019754 | -47.871596 |
| numero_exato | 35527620****** | RUA RIO TAPAJOS 756 | JARDIM JOCKEI CLUB A | 13565080 | -21.977902 | -47.899263 |
| numero_exato | 12507951****** | RUA MARCUS VINICIUS DE MELLO MORAES 343 | PARQUE SANTA FELICIA JARDIM | 13563304 | -21.99604 | -47.920034 |
| numero_exato | 28811295****** | RUA SAO PAULO 1677 | CENTRO | 13560053 | -22.011918 | -47.885991 |
| numero_exato | 44457369****** | RUA CONDE DO PINHAL 1742 | JARDIM SAO CARLOS | 13560648 | -22.017931 | -47.893152 |
| numero_exato | 62165659****** | RUA SAO PAULO 2731 | TIJUCO PRETO | 13566250 | -22.0018005 | -47.886083 |
| numero_exato | 29341045****** | ALAMEDA DOS CRISANTEMOS 724 | CIDADE JARDIM | 13566550 | -22.000758 | -47.893294 |
| numero_exato | 25432781****** | RUA PROFESSOR PAULO MONTE SERRAT 649 | JARDIM RICETTI | 13570003 | -22.029401 | -47.875807 |
| numero_exato | 55108302****** | RUA JOAO DE OLIVEIRA JUNIOR 50 | CENTRO | 13560170 | -22.015628387755104 | -47.8990521632653 |
| numero_exato | 49940894****** | RUA JULIANO PAROLO 476 | PARQUE INDUSTRIAL | 13564540 | -21.989643666666666 | -47.899165333333336 |
| numero_exato | 37751201****** | RUA PHILOMENA FAUVEL 1038 | JARDIM BEATRIZ | 13575120 | -22.040436 | -47.906509 |
| numero_exato | 45761746****** | RUA ELIAS POZZI 11 | RESIDENCIAL AMERICO ALVES MARGARIDO | 13567885 | -22.009655 | -47.866474 |
| numero_exato | 14878021****** | RUA BRUNO GIONGO 3574 | VILA DERIGGI | 13569231 | -22.010447 | -47.876177 |
| numero_exato | 20857072****** | RUA RUI BARBOSA 947 | VILA MONTEIRO (GLEBA I) | 13560330 | -22.018461 | -47.886738 |
| numero_exato | 42099510****** | RUA MARIO ROSSI 426 | CIDADE ARACY | 13573018 | -22.058473 | -47.8980745 |
| numero_exato | 42270275****** | RUA FRANCISCO CORREA BUENO 725 | JARDIM EMBARE | 13563888 | -21.966413 | -47.939414 |
| numero_exato | 41818525****** | RUA GENERAL OSORIO 1148 | JARDIM SAO CARLOS | 13560640 | -22.021634 | -47.888184 |
| numero_exato | 26927960****** | RUA ELIAS ARSENIOS 1444 | JARDIM CRUZEIRO DO SUL | 13572100 | -22.048095 | -47.887072 |
| numero_exato | 23282942****** | RUA CONDE DO PINHAL 1762 | JARDIM SAO CARLOS | 13560648 | -22.017927 | -47.892868 |
| numero_exato | 39682002****** | RUA DANTE PETRONI GALLI 512 | LOTEAMENTO MUNICIPAL SAO CARLOS 4 | 13563384 | -21.999715000000002 | -47.92596 |
| numero_exato | 32287857****** | RUA CORONEL CARLOS SIMPLICIO RODRIGUES 75 | JARDIM GIBERTONI | 13574580 | -22.019405 | -47.907554 |
| numero_exato | 49323674****** | RUA NILTON LUIZ MARQUES 32 | JARDIM DOS COQUEIROS | 13568854 | -21.996759 | -47.857721 |
| numero_exato | 28190884****** | AVENIDA PEDRO MUSZKAT 851 | RESIDENCIAL SAMAMBAIA | 13565543 | -21.961266 | -47.888484 |
| numero_exato | 33913959****** | RUA CONCEICAO DE TOLEDO PIZZA ZAMBEL 136 | RESIDENCIAL MONSENHOR ROMEU TORTORELLI | 13562521 | -22.005471 | -47.923956 |
| numero_exato | 18558686****** | RUA RIACHUELO 359 | CENTRO | 13560110 | -22.019279 | -47.895642 |
| numero_exato | 49406593****** | RUA ANTONIO BLANCO 437 | VILA COSTA DO SOL | 13566020 | -22.0023625 | -47.8868795 |
| numero_exato | 02230070****** | RUA JESUINO DE ARRUDA 2620 | CENTRO | 13560642 | -22.019672 | -47.885481 |
| numero_exato | 47870970****** | RUA SETE DE SETEMBRO 2390 | CENTRO | 13560181 | -22.015932272727273 | -47.887305909090905 |
| logradouro_cep | 08343492****** | RUA DOUTOR JOAQUIM INACIO DE MORAES S/N | VILA  IZABEL | 13570782 | -22.030764197740112 | -47.88313126553672 |
| logradouro_cep | 38495779****** | RUA LUIZ OLLAY 364 | CIDADE ARACY | 13573085 | -22.0586785 | -47.909302 |
| logradouro_cep | 51794287****** | RUA CONDE DO PINHAL 1807 | CENTRO | 13569030 | -22.017777 | -47.885587 |
| logradouro_cep | 46770643****** | RUA TREZE DE MAIO 3871 | VILA FARIA | 13569040 | -22.018055 | -47.873023 |
| logradouro_cep | 37760175****** | RUA GIUSEPPE BROGGIO 268 | CIDADE ARACY | 13573022 | -22.062079 | -47.892949 |
| logradouro_cep | 36893233****** | RUA CLEUSA APARECIDA SANT'ANA 267 | PARQUE NOVO MUNDO | 13573526 | -22.064157 | -47.882478 |
| logradouro_cep | 53693560****** | RUA 28 DE SETEMBRO 2079 | CENTRO | 13560270 | -22.01044 | -47.887965 |
| logradouro_cep | 45421918****** | ALAMEDA DAS AZALEIAS 120 | CIDADE JARDIM | 13566500 | -22.002253 | -47.892277 |
| logradouro_cep | 24227924****** | RODOVIA SP 318 S/N | DISTRITO DE AGUA VERMELHA | 13578000 | -21.869786916666666 | -47.914056888888894 |
| logradouro_cep | 37665436****** | RUA BERNARDO CERRUTTI 242 | JARDIM MEDEIROS | 13575263 | -22.037768333333332 | -47.916550666666666 |
| logradouro_cep | 41115141****** | RUA CONDE ROLAND VON FABER CASTELL 1000 | PARQUE DELTA | 13564670 | -21.990996 | -47.896625 |
| logradouro_cep | 40361782****** | RUA PADRE TEIXEIRA 1010 | CENTRO | 13560210 | -22.014204 | -47.896643 |
| logradouro_cep | 33718474****** | AVENIDA OTTO WERNER ROSEL 811 | JARDIM IPANEMA | 13563673 | -21.98666459276018 | -47.93878433031674 |
| logradouro_cep | 05019524****** | AVENIDA SAO CARLOS 2615 | CENTRO | 13560011 | -22.010088999999997 | -47.89055366666667 |
| logradouro_cep | 47973521****** | RUA QUINZE DE NOVEMBRO 3195 | CHACARA SAO JOAO | 13569220 | -22.012131 | -47.87899 |
| logradouro_cep | 58195470****** | RUA GEMINIANO COSTA 450 | CENTRO | 13569310 | -22.020839 | -47.896755 |
| logradouro_cep | 39755623****** | RUA DOM PEDRO II 1999 | VILA MONTEIRO (GLEBA I) | 13560320 | -22.008907 | -47.88796 |
| logradouro_cep | 11199622****** | AVENIDA SAO CARLOS 3111 | CENTRO | 13560001 | -22.015228 | -47.890749 |
| logradouro_cep | 41558525****** | RUA QUINZE DE NOVEMBRO 1132 | CENTRO | 13560240 | -22.012351 | -47.899673 |
| logradouro_cep | 20997553****** | AVENIDA JOSE PEREIRA LOPES 525 | VILA PRADO | 13574380 | -22.02256 | -47.905578 |
| logradouro_cep | 36849862****** | AVENIDA DONATO PEDRINO 649 | LOTEAMENTO SOCIAL ANTENOR GARCIA | 13573310 | -22.053626 | -47.9193715 |
| logradouro_cep | 12264490****** | RUA MARINO PELLEGRINI 686 | PARQUE SAO JOSE | 13570833 | -22.037042 | -47.878778 |
| logradouro_cep | 36764887****** | RUA NICOLINO BRUNO 22 | PARQUE PRIMAVERA | 13567580 | -22.007497 | -47.867418 |
| logradouro_cep | 44967926****** | RUA AQUIDABAN 589 | CENTRO | 13560120 | -22.019113 | -47.894613 |
| logradouro_cep | 38948608****** | RUA AMADEU AMARAL 681 | VILA MARCELINO | 13570592 | -22.03213 | -47.887295 |
| logradouro_cep | 44071026****** | AVENIDA OTTO WERNER ROSEL 811 | JARDIM IPANEMA | 13563673 | -21.98666459276018 | -47.93878433031674 |
| logradouro_cep | 38905338****** | RUA PROFESSORA ELYDIA BENETTI 1564 | JARDIM BEATRIZ | 13575060 | -22.037954 | -47.903881 |
| logradouro_cep | 31406743****** | AVENIDA DOUTOR CARLOS BOTELHO 2140 | CENTRO | 13561003 | -22.011257 | -47.887461 |
| logradouro_cep | 14601177****** | RUA QUINZE DE NOVEMBRO 1470 | CENTRO | 13560240 | -22.012459 | -47.896318 |
| logradouro_cep | 96592571****** | RUA CAMPOS SALLES 87 | VILA MONTEIRO | 13560350 | -22.020495 | -47.884645 |

## Por bairro

| Bairro | Nível | Total |
|---|---|---:|
|  RURAL | cep | 1 |
| (sem bairro) | cep | 16 |
| (sem bairro) | logradouro_cep | 7 |
| (sem bairro) | numero_exato | 8 |
| --- | cep | 1 |
| . | nao_localizado | 1 |
| /CENTRO | numero_exato | 1 |
| ACESSO A AGUA VERMELHA | logradouro_cep | 3 |
| AGUA FRIA | cep | 10 |
| AGUA VERM A STA EUDO | cep | 1 |
| AGUA VERMELHA | cep | 139 |
| AGUA VERMELHA | logradouro_cep | 13 |
| AGUA VERMELHA | nao_localizado | 13 |
| AGUA VERMELHA | numero_exato | 24 |
| AGUA VERMELHA / SANTA EUDOXIA | cep | 1 |
| ALTO DA LAGOA | cep | 2 |
| ALTOS DO SANTA FELICIA | cep | 1 |
| AMERICO A. MARGARIDO | nao_localizado | 1 |
| AMERICO ALVES MARGARIDO | cep | 1 |
| ANA PRADO | cep | 1 |
| ANTENOR GARCIA | cep | 6 |
| ANTENOR GARCIA | logradouro_cep | 2 |
| ANTENOR GARCIA | numero_exato | 4 |
| APARECIDA | cep | 1 |
| APORA DE SAO FERNANDO | cep | 3 |
| APORA SAO FERNANDO | cep | 1 |
| ARACE DE SANTO ANTONIO | cep | 2 |
| ARACE DE SANTO ANTONIO III | cep | 1 |
| ARACE DE STO ANTONIO | cep | 3 |
| ARACE DE STO ANTONIO II | cep | 1 |
| ARACE I | cep | 1 |
| ARACE SANTO ANTONIO | cep | 2 |
| ARACE SANTO ANTONIO III | nao_localizado | 1 |
| ARACI I | numero_exato | 1 |
| AREA RURA | cep | 1 |
| AREA RURAL | cep | 2 |
| AREA RURAL | logradouro_cep | 4 |
| AREA RURAL DE SAO CARLOS | cep | 84 |
| AREA RURAL DE SAO CARLOS | logradouro_cep | 2 |
| AREA RURAL DE SAO CARLOS APORA SAO FERNANDO | cep | 1 |
| ARNOLD SCHIMIDT | numero_exato | 2 |
| ARNON DE MELO | logradouro_cep | 1 |
| ARONA | cep | 1 |
| ASTOLPHO LUIZ PRADO | numero_exato | 1 |
| AZUL VILLE | cep | 1 |
| AZULVILLE | cep | 2 |
| AZULVILLE | numero_exato | 3 |
| AZULVILLE 2 | cep | 13 |
| AZULVILLE 2 | logradouro_cep | 3 |
| AZULVILLE 2 | numero_exato | 38 |
| AZULVILLE I | cep | 13 |
| AZULVILLE I | logradouro_cep | 4 |
| AZULVILLE I | numero_exato | 64 |
| AZULVILLE II | numero_exato | 1 |
| AZUVILLE | numero_exato | 1 |
| Agua Vermelha | cep | 5 |
| Azulville | cep | 1 |
| BABILONIA | cep | 26 |
| BABILONIA | nao_localizado | 2 |
| BABILONIA RURAL | cep | 1 |
| BAIRRO AGUA VERMELHA | cep | 1 |
| BAIRRO AZULVILLE | cep | 1 |
| BAIRRO BABILONIA | cep | 2 |
| BAIRRO BOA VISTA | cep | 1 |
| BAIRRO COSTA DO SOL | numero_exato | 1 |
| BAIRRO DA BABILONIA | cep | 1 |
| BAIRRO DO 29 | cep | 1 |
| BAIRRO DO EMBARE | cep | 1 |
| BAIRRO DO MELLO | nao_localizado | 3 |
| BAIRRO DO MELO | cep | 1 |
| BAIRRO MATADOURO | cep | 2 |
| BAIRRO MOJOLINHO | nao_localizado | 1 |
| BAIRRO RURAL | cep | 2 |
| BAIRRO RURAL | logradouro_cep | 1 |
| BAIRRO TIJUCO PRETO | logradouro_cep | 1 |
| BAIRRO TIJUCO PRETO | numero_exato | 1 |
| BAIRRO VILA LUTFALLA | numero_exato | 1 |
| BAIRRO VINTE E NOVE | nao_localizado | 1 |
| BALNEARIA CONCORDIA | cep | 1 |
| BALNEARIO 29 | cep | 5 |
| BALNEARIO CONCORDIA | cep | 1 |
| BALNERIO 29 | cep | 1 |
| BELA  VISTA | cep | 1 |
| BELA VISTA | cep | 14 |
| BELA VISTA | logradouro_cep | 2 |
| BELA VISTA | numero_exato | 8 |
| BELAVISTA | cep | 1 |
| BILA BOA VISTA 1 | cep | 1 |
| BOA VISTA | cep | 26 |
| BOA VISTA | logradouro_cep | 7 |
| BOA VISTA | numero_exato | 19 |
| BOA VISTA 1 | numero_exato | 1 |
| BOA VISTA 2 | cep | 1 |
| BOA VISTA II | cep | 1 |
| BOA VISTA II | logradouro_cep | 2 |
| BOA VISTA II | numero_exato | 2 |
| BOSQUE DE SAO CARLOS | nao_localizado | 4 |
| BOSQUE DE SAO CARLOS | numero_exato | 1 |
| BOTAFOGO | cep | 4 |
| BOTAFOGO | nao_localizado | 2 |
| BOTAFOGO | numero_exato | 2 |
| BOTAFOGO 1 | numero_exato | 1 |
| C RES ROMEU SANTINI | cep | 1 |
| C.HAB ROMEU SANTINI | nao_localizado | 1 |
| C.HAB.ROMEU SANTINI | cep | 2 |
| CACHIM | cep | 1 |
| CAMPUS USP | cep | 1 |
| CAMPUS-SAO CARLOS | cep | 1 |
| CAN CAN | cep | 1 |
| CAN-CAN | logradouro_cep | 1 |
| CASTELO BRANCO | numero_exato | 1 |
| CDO R MONTREAL | cep | 1 |
| CEAT | cep | 36 |
| CEAT | logradouro_cep | 11 |
| CEAT | nao_localizado | 19 |
| CEAT | numero_exato | 43 |
| CEAT DR EMILIO FEHR | cep | 1 |
| CEAT DR EMILIO FEHR | logradouro_cep | 1 |
| CEAT DR. EMILIO FEHR | cep | 4 |
| CENTO | cep | 1 |
| CENTREVILLE | cep | 80 |
| CENTREVILLE | logradouro_cep | 22 |
| CENTREVILLE | nao_localizado | 2 |
| CENTREVILLE | numero_exato | 344 |
| CENTRO | cep | 479 |
| CENTRO | logradouro_cep | 1,347 |
| CENTRO | nao_localizado | 87 |
| CENTRO | numero_exato | 2,556 |
| CENTRO AGUA VERMELHA | cep | 1 |
| CENTRO AGUA VERMELHA | numero_exato | 2 |
| CENTRO EMPRESARIAL DE ALTA TECNOLOGIA | numero_exato | 1 |
| CENTRO EMPRESARIAL DE ALTA TECNOLOGIA (CEAT) | logradouro_cep | 1 |
| CENTRO LOGISTICO MODENUTI | logradouro_cep | 1 |
| CENTRO SANTA EUDOXIA | cep | 1 |
| CENTRO SEDE | cep | 1 |
| CENTRO STA EUDOXIA | cep | 1 |
| CH DO PARQUE | cep | 2 |
| CH. DAS PALMEIRAS | cep | 1 |
| CHAC REC. MONT CARLO | cep | 1 |
| CHACARA DAS FLORES | cep | 1 |
| CHACARA DO CAXIMBO | logradouro_cep | 1 |
| CHACARA DO PARQUE | cep | 2 |
| CHACARA FERRADURA | cep | 4 |
| CHACARA LEILA | cep | 4 |
| CHACARA LEILA | logradouro_cep | 1 |
| CHACARA LEILA | numero_exato | 1 |
| CHACARA MONJOLINHO | logradouro_cep | 1 |
| CHACARA NOSSA SENHORA DE FATIM | cep | 1 |
| CHACARA NOSSA SENHORA DE FATIMA | cep | 2 |
| CHACARA PARAISO | cep | 1 |
| CHACARA PAROLLO | cep | 3 |
| CHACARA PAROLLO | logradouro_cep | 21 |
| CHACARA PAROLLO | numero_exato | 23 |
| CHACARA PARQUE CLUB | cep | 15 |
| CHACARA PARQUE CLUB | logradouro_cep | 3 |
| CHACARA PARQUE CLUB | numero_exato | 65 |
| CHACARA PARQUE CLUBE | numero_exato | 1 |
| CHACARA PRQ CLUBD | numero_exato | 1 |
| CHACARA SANTA CRUZ | logradouro_cep | 1 |
| CHACARA SAO CAETANO | logradouro_cep | 3 |
| CHACARA SAO CAETANO | numero_exato | 14 |
| CHACARA SAO JOAO | cep | 4 |
| CHACARA SAO JOAO | logradouro_cep | 38 |
| CHACARA SAO JOAO | numero_exato | 15 |
| CHACARA VALINHOS | logradouro_cep | 1 |
| CHARARA PAROLLO | numero_exato | 1 |
| CHIARI | cep | 1 |
| CID ARACY | cep | 1 |
| CID UNIVERSITARIA | cep | 1 |
| CID UNIVERSITARIA | numero_exato | 1 |
| CIDADE | logradouro_cep | 1 |
| CIDADE ARACI II | cep | 1 |
| CIDADE ARACY | cep | 153 |
| CIDADE ARACY | logradouro_cep | 283 |
| CIDADE ARACY | nao_localizado | 11 |
| CIDADE ARACY | numero_exato | 1,426 |
| CIDADE ARACY   I | numero_exato | 1 |
| CIDADE ARACY 1 | logradouro_cep | 1 |
| CIDADE ARACY II | cep | 2 |
| CIDADE ARACY II | logradouro_cep | 1 |
| CIDADE ARACY II | numero_exato | 4 |
| CIDADE JARDIM | cep | 68 |
| CIDADE JARDIM | logradouro_cep | 94 |
| CIDADE JARDIM | nao_localizado | 4 |
| CIDADE JARDIM | numero_exato | 375 |
| CIDADE JD | logradouro_cep | 1 |
| CIDADE UNIVERSITARI | cep | 1 |
| CIDADE UNIVERSITARIA | cep | 1 |
| CIDADE UNIVERSITARIA | numero_exato | 2 |
| CJ HAB WALDOMIRO L SOBRINHO | numero_exato | 1 |
| CJ.604 EDF. SATELITE | numero_exato | 1 |
| CON HAB SANTA ANGELINA | numero_exato | 1 |
| CONCORDIA | cep | 1 |
| COND PARQ RESID DAMHA III | numero_exato | 1 |
| COND RES MONTREAL | cep | 1 |
| COND. RES. VILLENEUVE I | cep | 1 |
| COND. RESID. SWISS PARK | logradouro_cep | 1 |
| COND.ARACE DE SANTO ANTONIO | cep | 1 |
| CONDE DO PINHAL | cep | 2 |
| CONDOMINIO ECO-ESPORTIVO DAMHA IV | nao_localizado | 1 |
| CONDOMINIO PARQUE RESIDENCIAL DAMHA III | nao_localizado | 1 |
| CONDOMINIO PARQUE RESIDENCIAL DAMHA L | nao_localizado | 1 |
| CONDOMINIO PARQUE RESIDENCIAL DAMHA LLL | nao_localizado | 6 |
| CONDOMINIO PARQUE RESIDENCIAL DAMHA V | nao_localizado | 1 |
| CONDOMINIO RESIDENCIAL DAMHA II | numero_exato | 2 |
| CONDOMINIO RESIDENCIAL ELDORADO | numero_exato | 1 |
| CONDOMINIO RESIDENCIAL MONTREAL | cep | 36 |
| CONDOMINIO RESIDENCIAL QUEBEC | cep | 47 |
| CONDOMINIO RESIDENCIAL QUEBEC | nao_localizado | 2 |
| CONDOMINIO RESIDENCIAL SWISS PARK | logradouro_cep | 2 |
| CONDOMINIO TERRA NOVA RODOBENS SAO CARLOS I | cep | 1 |
| CONDOMINIO TERRA NOVA RODOBENS SAO CARLOS I | nao_localizado | 3 |
| CONDOMINIO VILLAGE DAMHA III | numero_exato | 1 |
| CONDOMINIO VILLAGE SAO CARLOS IV | nao_localizado | 12 |
| CONDOMINIO: VILLAGE DAMHA III | numero_exato | 1 |
| CONJ HAB JOAO TAVONI | cep | 1 |
| CONJ HAB STA ANGELINA | numero_exato | 1 |
| CONJ. HAB. ARNON DE MELLO | numero_exato | 1 |
| CONJ. HABITACIONAL JOAO TAVONI | cep | 1 |
| CONJ. ROMEU SANTINI | cep | 1 |
| CONJUNTO CASTELO BRANCO | nao_localizado | 1 |
| CONJUNTO HABITACIONAL DOM CONSTANTINO AMSTALDEN | logradouro_cep | 32 |
| CONJUNTO HABITACIONAL DOM CONSTANTINO AMSTALDEN | numero_exato | 187 |
| CONJUNTO HABITACIONAL PLANALTO VERDE | cep | 5 |
| CONJUNTO HABITACIONAL PLANALTO VERDE | logradouro_cep | 11 |
| CONJUNTO HABITACIONAL PLANALTO VERDE | numero_exato | 120 |
| CONJUNTO HABITACIONAL RESIDENCIAL ITATIAIA | logradouro_cep | 1 |
| CONJUNTO HABITACIONAL RESIDENCIAL ITATIAIA | numero_exato | 10 |
| CONJUNTO HABITACIONAL SANTA ANGELINA | logradouro_cep | 18 |
| CONJUNTO HABITACIONAL SANTA ANGELINA | numero_exato | 208 |
| CONJUNTO HABITACIONAL WALDOMIRO LOBBE SOBRINHO | logradouro_cep | 8 |
| CONJUNTO HABITACIONAL WALDOMIRO LOBBE SOBRINHO | nao_localizado | 9 |
| CONJUNTO HABITACIONAL WALDOMIRO LOBBE SOBRINHO | numero_exato | 15 |
| CONVIVIO RESIDENCIAL ISE KOIZUME | nao_localizado | 3 |
| COOPERATIVA HABITACIONAL AZULVILLE | numero_exato | 8 |
| CORREGO DO RUMO | cep | 1 |
| COSTA DO SOL | numero_exato | 1 |
| CRUZEIRO DO SUL | cep | 1 |
| CRUZEIRO DO SUL | logradouro_cep | 1 |
| CRUZEIRO DO SUL | numero_exato | 1 |
| D.SANTA EUDOXIA | numero_exato | 1 |
| DCE | cep | 1 |
| DIS.IND.M.ABDELNUR | cep | 1 |
| DIST AGUA VERMELHA | cep | 3 |
| DIST INDL CEAT | logradouro_cep | 1 |
| DIST. STA EUDOXIA | cep | 1 |
| DIST.AGUA VERMELHA | cep | 1 |
| DIST.I.DR.FEHR | cep | 1 |
| DISTR INDUSTRIAL CEAT | numero_exato | 1 |
| DISTRITO | cep | 1 |
| DISTRITO AGUA VERMELHA | cep | 5 |
| DISTRITO AGUA VERMELHA | logradouro_cep | 3 |
| DISTRITO AGUA VERMELHA | numero_exato | 5 |
| DISTRITO DE AGUA VERMELHA | cep | 26 |
| DISTRITO DE AGUA VERMELHA | logradouro_cep | 5 |
| DISTRITO DE AGUA VERMELHA | numero_exato | 4 |
| DISTRITO DE SANTA EUDOXIA | cep | 3 |
| DISTRITO INDUSTRIAL | cep | 3 |
| DISTRITO INDUSTRIAL | logradouro_cep | 5 |
| DISTRITO INDUSTRIAL | numero_exato | 3 |
| DISTRITO INDUSTRIAL - CEAT | logradouro_cep | 1 |
| DISTRITO INDUSTRIAL MIG | cep | 1 |
| DISTRITO INDUSTRIAL MIGUEL ABDELNUR | logradouro_cep | 102 |
| DISTRITO INDUSTRIAL MIGUEL ABDELNUR | numero_exato | 65 |
| DISTRITO SANTA EUDOXIA | cep | 2 |
| DISTRITO STA EUDOXIA | cep | 2 |
| DO MELLO | cep | 1 |
| DOURADINHO | numero_exato | 1 |
| DR EMILIO FEHR | numero_exato | 1 |
| DR SILVIO VILLARI | cep | 1 |
| DR. EMILIO FEHR | numero_exato | 1 |
| DT SANTA EUDOXIA | cep | 1 |
| DT STA EUDOXIA | cep | 1 |
| EMBARE | cep | 2 |
| EMBARE | logradouro_cep | 1 |
| ENCONTRO VALPARAISO 2 | cep | 1 |
| ENCONTRO VALPARAISO I | nao_localizado | 5 |
| ENCONTRO VALPARAISO II | cep | 1 |
| ENCONTRO VALPARAISO II | logradouro_cep | 2 |
| ENCONTRO VALPARAISO II | nao_localizado | 2 |
| ESPRAIADO | cep | 1 |
| EST BALNEARIA CONCORDIA | cep | 1 |
| ESTANCIA BALNEARIA CONCORDIA | cep | 1 |
| ESTANCIA BALNEARIA CONCORDIA | logradouro_cep | 1 |
| ESTANCIA BALNEARIO CONCORDIA | cep | 1 |
| ESTANCIA MARIA ALICE | numero_exato | 1 |
| ESTANCIA MARIA ALICE PROLONGAMENTO | cep | 8 |
| ESTANCIA MR | cep | 1 |
| ESTANCIA SANTA LUCIA | cep | 2 |
| ESTANCIA SUICA | logradouro_cep | 4 |
| ESTANCIA SUICA | numero_exato | 1 |
| ESTRADA DO BROA KM 55 | cep | 1 |
| ESTRADA VINCINAL DA BABILONIA | cep | 4 |
| FAIXA AZUL | numero_exato | 1 |
| FAZENDA AGUA BRANCA | cep | 1 |
| FAZENDA AGUAS DA PRATA | cep | 1 |
| FAZENDA AGUAS DA PRATA - ZR | cep | 1 |
| FAZENDA BARRINHA | cep | 1 |
| FAZENDA DO URSO | cep | 12 |
| FAZENDA GRANDE | cep | 1 |
| FAZENDA SAMAMBAIA | cep | 1 |
| FAZENDA SANTA ALICE | cep | 1 |
| FAZENDA SANTO ANTONIO | cep | 1 |
| FAZENDA SAO FRANCISCO | cep | 1 |
| FERNANDO COLLOR | cep | 1 |
| GLEBA 21-PARQUE FLORESTAL ERVA II | nao_localizado | 1 |
| GRANJA SAO CARLOS | numero_exato | 1 |
| GRANJA SAO JUDAS TADEU | nao_localizado | 1 |
| GRANJA SOA JUDAS TADEU | logradouro_cep | 1 |
| HIPODROMO | cep | 1 |
| II DISTRITO INDUSTR. | numero_exato | 1 |
| INDUSTRIAL ARONA | cep | 1 |
| INTERIOR | cep | 1 |
| INVERNADA | cep | 1 |
| ITAGUASSU | cep | 1 |
| ITAIPU | cep | 1 |
| J SANTA FELICIA | numero_exato | 1 |
| J SAO PAULO | cep | 1 |
| JACARE | cep | 2 |
| JACRUZEIRO DO SUL | cep | 1 |
| JAD CRUZEIRO DO SUL | numero_exato | 1 |
| JARD SAO CARLOS | logradouro_cep | 1 |
| JARDIM | cep | 1 |
| JARDIM  BEATRIZ | cep | 1 |
| JARDIM  NOVA SAO CARLOS | logradouro_cep | 1 |
| JARDIM  TANGARA | numero_exato | 2 |
| JARDIM ACAPULCO | cep | 26 |
| JARDIM ACAPULCO | logradouro_cep | 5 |
| JARDIM ACAPULCO | nao_localizado | 7 |
| JARDIM ACAPULCO | numero_exato | 58 |
| JARDIM AGUA VERMELHA | cep | 9 |
| JARDIM ALVORADA | cep | 11 |
| JARDIM ALVORADA | logradouro_cep | 23 |
| JARDIM ALVORADA | numero_exato | 505 |
| JARDIM ARAUCARIA | cep | 7 |
| JARDIM ARAUCARIA | logradouro_cep | 7 |
| JARDIM ARAUCARIA | numero_exato | 113 |
| JARDIM AZULVILLE I | cep | 1 |
| JARDIM BANDEIRANTES | cep | 24 |
| JARDIM BANDEIRANTES | logradouro_cep | 139 |
| JARDIM BANDEIRANTES | numero_exato | 366 |
| JARDIM BEATRIZ | cep | 90 |
| JARDIM BEATRIZ | logradouro_cep | 30 |
| JARDIM BEATRIZ | numero_exato | 296 |
| JARDIM BELVEDERE | cep | 1 |
| JARDIM BELVEDERE | numero_exato | 1 |
| JARDIM BELVERDERE | cep | 1 |
| JARDIM BETANIA | numero_exato | 1 |
| JARDIM BETHANIA | cep | 41 |
| JARDIM BETHANIA | logradouro_cep | 11 |
| JARDIM BETHANIA | numero_exato | 109 |
| JARDIM BICAO | cep | 11 |
| JARDIM BICAO | logradouro_cep | 20 |
| JARDIM BICAO | numero_exato | 94 |
| JARDIM BOTAFOGO | cep | 8 |
| JARDIM BOTAFOGO | logradouro_cep | 3 |
| JARDIM BOTAFOGO | numero_exato | 6 |
| JARDIM BOTAFOGO 1 | cep | 6 |
| JARDIM BOTAFOGO 1 | logradouro_cep | 29 |
| JARDIM BOTAFOGO 1 | numero_exato | 114 |
| JARDIM BOTAFOGO I | numero_exato | 1 |
| JARDIM BRASIL | cep | 16 |
| JARDIM BRASIL | logradouro_cep | 73 |
| JARDIM BRASIL | numero_exato | 243 |
| JARDIM CARDINALI | numero_exato | 1 |
| JARDIM CARDINALLI | cep | 14 |
| JARDIM CARDINALLI | logradouro_cep | 19 |
| JARDIM CARDINALLI | numero_exato | 112 |
| JARDIM CARDINALLI - COND NOSS SENH NAZARE | numero_exato | 1 |
| JARDIM CENTENARIO | cep | 29 |
| JARDIM CENTENARIO | logradouro_cep | 13 |
| JARDIM CENTENARIO | numero_exato | 137 |
| JARDIM CITELLI | numero_exato | 2 |
| JARDIM CRUZ.DO SUL | numero_exato | 1 |
| JARDIM CRUZEIRO DO SUL | cep | 37 |
| JARDIM CRUZEIRO DO SUL | logradouro_cep | 58 |
| JARDIM CRUZEIRO DO SUL | numero_exato | 571 |
| JARDIM CRUZEIRO DO SUL, | numero_exato | 1 |
| JARDIM CRUZEIRO SUL | numero_exato | 1 |
| JARDIM DAS FLORES | cep | 1 |
| JARDIM DAS ROSAS | numero_exato | 3 |
| JARDIM DAS TORRES | cep | 12 |
| JARDIM DAS TORRES | logradouro_cep | 21 |
| JARDIM DAS TORRES | nao_localizado | 11 |
| JARDIM DAS TORRES | numero_exato | 165 |
| JARDIM DAS TORRES PROLONGAMENTO | cep | 11 |
| JARDIM DAS TORRES PROLONGAMENTO | logradouro_cep | 7 |
| JARDIM DAS TORRES PROLONGAMENTO | numero_exato | 71 |
| JARDIM DE CRESCI | cep | 4 |
| JARDIM DE CRESCI | logradouro_cep | 1 |
| JARDIM DE CRESCI | numero_exato | 44 |
| JARDIM DO BOSQUE | cep | 3 |
| JARDIM DO BOSQUE | logradouro_cep | 4 |
| JARDIM DO BOSQUE | nao_localizado | 3 |
| JARDIM DO BOSQUE | numero_exato | 11 |
| JARDIM DONA FRANCISCA | cep | 44 |
| JARDIM DONA FRANCISCA | logradouro_cep | 3 |
| JARDIM DONA FRANCISCA | nao_localizado | 13 |
| JARDIM DONA FRANCISCA | numero_exato | 53 |
| JARDIM DOS COQUEIROS | cep | 38 |
| JARDIM DOS COQUEIROS | logradouro_cep | 13 |
| JARDIM DOS COQUEIROS | numero_exato | 72 |
| JARDIM EMBARE | cep | 10 |
| JARDIM EMBARE | logradouro_cep | 69 |
| JARDIM EMBARE | numero_exato | 349 |
| JARDIM GIBERTONI | cep | 7 |
| JARDIM GIBERTONI | logradouro_cep | 4 |
| JARDIM GIBERTONI | nao_localizado | 1 |
| JARDIM GIBERTONI | numero_exato | 119 |
| JARDIM GILBERTONI | logradouro_cep | 1 |
| JARDIM GILBERTONI | numero_exato | 1 |
| JARDIM GONZAGA | logradouro_cep | 5 |
| JARDIM GONZAGA | numero_exato | 13 |
| JARDIM GUANABARA | cep | 36 |
| JARDIM GUANABARA | logradouro_cep | 24 |
| JARDIM GUANABARA | nao_localizado | 12 |
| JARDIM GUANABARA (CAN CAN) | logradouro_cep | 1 |
| JARDIM HAWAY | cep | 2 |
| JARDIM HAWAY | numero_exato | 1 |
| JARDIM HIKARE | cep | 14 |
| JARDIM HIKARE | logradouro_cep | 5 |
| JARDIM HIKARE | numero_exato | 40 |
| JARDIM HIKARI | logradouro_cep | 7 |
| JARDIM HIKARI | numero_exato | 166 |
| JARDIM INDUSTRIAL JOAO LEOPOLDINO | logradouro_cep | 1 |
| JARDIM INDUSTRIAL JOAO LEOPOLDINO | numero_exato | 2 |
| JARDIM IPANEMA | cep | 6 |
| JARDIM IPANEMA | logradouro_cep | 188 |
| JARDIM IPANEMA | nao_localizado | 1 |
| JARDIM IPANEMA | numero_exato | 479 |
| JARDIM IPANEMA - MORADAS SAO CARLOS III | logradouro_cep | 1 |
| JARDIM ITAMARATI | cep | 1 |
| JARDIM ITAMARATY | numero_exato | 1 |
| JARDIM ITARARE | cep | 8 |
| JARDIM ITARARE | logradouro_cep | 3 |
| JARDIM ITARARE - SANTA EUDOXIA | numero_exato | 1 |
| JARDIM ITARARE - STA EUDOXIA | numero_exato | 1 |
| JARDIM ITARARE, DISTRITO SANTA EDOXIA | numero_exato | 1 |
| JARDIM ITARARE- SANTA EUDOXIA | cep | 1 |
| JARDIM JOCKEI CLUB | cep | 1 |
| JARDIM JOCKEI CLUB | logradouro_cep | 2 |
| JARDIM JOCKEI CLUB | numero_exato | 10 |
| JARDIM JOCKEI CLUB A | cep | 3 |
| JARDIM JOCKEI CLUB A | logradouro_cep | 22 |
| JARDIM JOCKEI CLUB A | nao_localizado | 1 |
| JARDIM JOCKEI CLUB A | numero_exato | 239 |
| JARDIM JOCKEY CLUB | cep | 2 |
| JARDIM JOCKEY CLUB | logradouro_cep | 1 |
| JARDIM JOCKEY CLUB | nao_localizado | 2 |
| JARDIM JOCKEY CLUB | numero_exato | 11 |
| JARDIM JOCKEY CLUB A | cep | 1 |
| JARDIM JOCKEY CLUB A | numero_exato | 8 |
| JARDIM JOCKEY CLUBE | cep | 1 |
| JARDIM JOCKEY CLUBE | logradouro_cep | 68 |
| JARDIM JOCKEY CLUBE | nao_localizado | 10 |
| JARDIM JOCKEY CLUBE | numero_exato | 326 |
| JARDIM LETICIA | cep | 3 |
| JARDIM LETICIA | nao_localizado | 1 |
| JARDIM LUFTALLA | cep | 1 |
| JARDIM LUTFALA | cep | 2 |
| JARDIM LUTFALLA | cep | 91 |
| JARDIM LUTFALLA | logradouro_cep | 9 |
| JARDIM LUTFALLA | numero_exato | 75 |
| JARDIM MACARENCO | cep | 30 |
| JARDIM MACARENCO | logradouro_cep | 9 |
| JARDIM MACARENCO | numero_exato | 36 |
| JARDIM MACARENGO | cep | 46 |
| JARDIM MACARENGO | logradouro_cep | 24 |
| JARDIM MACARENGO | numero_exato | 85 |
| JARDIM MARACANA | cep | 10 |
| JARDIM MARACANA | logradouro_cep | 24 |
| JARDIM MARACANA | numero_exato | 31 |
| JARDIM MARIA ALICE | nao_localizado | 6 |
| JARDIM MARIA ALICE | numero_exato | 1 |
| JARDIM MARTINELLI | logradouro_cep | 6 |
| JARDIM MARTINELLI | numero_exato | 30 |
| JARDIM MEDEIROS | cep | 50 |
| JARDIM MEDEIROS | logradouro_cep | 10 |
| JARDIM MEDEIROS | nao_localizado | 3 |
| JARDIM MEDEIROS | numero_exato | 175 |
| JARDIM MERCEDES | cep | 11 |
| JARDIM MERCEDES | logradouro_cep | 4 |
| JARDIM MERCEDES | numero_exato | 79 |
| JARDIM MONIQUE | numero_exato | 2 |
| JARDIM MONTE CARLO | cep | 2 |
| JARDIM MORUMBI | logradouro_cep | 2 |
| JARDIM MUNIQUE | cep | 8 |
| JARDIM MUNIQUE | logradouro_cep | 31 |
| JARDIM MUNIQUE | nao_localizado | 1 |
| JARDIM MUNIQUE | numero_exato | 249 |
| JARDIM NOSSA SENHORA APARECIDA | cep | 6 |
| JARDIM NOSSA SENHORA APARECIDA | logradouro_cep | 2 |
| JARDIM NOSSA SENHORA APARECIDA | numero_exato | 40 |
| JARDIM NOVA S CARLO | numero_exato | 1 |
| JARDIM NOVA SANTA PAULA | cep | 24 |
| JARDIM NOVA SANTA PAULA | logradouro_cep | 31 |
| JARDIM NOVA SANTA PAULA | numero_exato | 105 |
| JARDIM NOVA SAO CARLORS | cep | 1 |
| JARDIM NOVA SAO CARLOS | cep | 75 |
| JARDIM NOVA SAO CARLOS | logradouro_cep | 18 |
| JARDIM NOVA SAO CARLOS | nao_localizado | 1 |
| JARDIM NOVA SAO CARLOS | numero_exato | 127 |
| JARDIM NOVA SO CARLOS | cep | 1 |
| JARDIM NOVA SO CARLOS | numero_exato | 1 |
| JARDIM NOVO HORIZONTE | cep | 51 |
| JARDIM NOVO HORIZONTE | logradouro_cep | 13 |
| JARDIM NOVO HORIZONTE | numero_exato | 27 |
| JARDIM PACAEMBU | cep | 1 |
| JARDIM PACAEMBU | logradouro_cep | 26 |
| JARDIM PACAEMBU | numero_exato | 190 |
| JARDIM PARAISO | cep | 47 |
| JARDIM PARAISO | logradouro_cep | 36 |
| JARDIM PARAISO | numero_exato | 346 |
| JARDIM PAULISTA | cep | 1 |
| JARDIM PAULISTA | logradouro_cep | 10 |
| JARDIM PAULISTA | numero_exato | 142 |
| JARDIM PAULISTANO | cep | 3 |
| JARDIM PAULISTANO | logradouro_cep | 26 |
| JARDIM PAULISTANO | numero_exato | 150 |
| JARDIM PRESIDENTE COLLOR | cep | 2 |
| JARDIM PRESIDENTE COLLOR | numero_exato | 2 |
| JARDIM PRIMAVERA | numero_exato | 1 |
| JARDIM REAL | cep | 18 |
| JARDIM REAL | logradouro_cep | 7 |
| JARDIM REAL | numero_exato | 56 |
| JARDIM RICETI | cep | 1 |
| JARDIM RICETTI | cep | 56 |
| JARDIM RICETTI | logradouro_cep | 37 |
| JARDIM RICETTI | numero_exato | 271 |
| JARDIM SANTA  HELENA | cep | 1 |
| JARDIM SANTA ELISA | logradouro_cep | 1 |
| JARDIM SANTA ELISA | numero_exato | 10 |
| JARDIM SANTA FELICIA | cep | 10 |
| JARDIM SANTA FELICIA | logradouro_cep | 3 |
| JARDIM SANTA FELICIA | nao_localizado | 1 |
| JARDIM SANTA FELICIA | numero_exato | 31 |
| JARDIM SANTA HELENA | cep | 6 |
| JARDIM SANTA HELENA | logradouro_cep | 2 |
| JARDIM SANTA HELENA | nao_localizado | 1 |
| JARDIM SANTA HELENA | numero_exato | 2 |
| JARDIM SANTA JULIA | logradouro_cep | 1 |
| JARDIM SANTA JULIA | numero_exato | 7 |
| JARDIM SANTA MARIA | cep | 1 |
| JARDIM SANTA MARIA | logradouro_cep | 2 |
| JARDIM SANTA MARIA | numero_exato | 1 |
| JARDIM SANTA MARIA II | cep | 28 |
| JARDIM SANTA MARIA II | logradouro_cep | 26 |
| JARDIM SANTA MARIA II | nao_localizado | 5 |
| JARDIM SANTA MARIA II | numero_exato | 32 |
| JARDIM SANTA MARTA | cep | 1 |
| JARDIM SANTA MONICA | numero_exato | 1 |
| JARDIM SANTA PAULA | cep | 16 |
| JARDIM SANTA PAULA | logradouro_cep | 30 |
| JARDIM SANTA PAULA | numero_exato | 258 |
| JARDIM SANTA TERESA | cep | 1 |
| JARDIM SANTA TEREZA | cep | 6 |
| JARDIM SANTA TEREZA | logradouro_cep | 14 |
| JARDIM SANTA TEREZA | numero_exato | 44 |
| JARDIM SAO CARLOS | cep | 50 |
| JARDIM SAO CARLOS | logradouro_cep | 163 |
| JARDIM SAO CARLOS | nao_localizado | 2 |
| JARDIM SAO CARLOS | numero_exato | 858 |
| JARDIM SAO CARLOS 5 | cep | 12 |
| JARDIM SAO CARLOS 5 | logradouro_cep | 15 |
| JARDIM SAO CARLOS 5 | numero_exato | 161 |
| JARDIM SAO CARLOS V | numero_exato | 1 |
| JARDIM SAO JOAO | numero_exato | 1 |
| JARDIM SAO JOAO BATISTA | cep | 2 |
| JARDIM SAO JOAO BATISTA | logradouro_cep | 37 |
| JARDIM SAO JOAO BATISTA | numero_exato | 233 |
| JARDIM SAO PAULO | cep | 81 |
| JARDIM SAO PAULO | logradouro_cep | 19 |
| JARDIM SAO PAULO | numero_exato | 169 |
| JARDIM SAO RAFAEL | cep | 36 |
| JARDIM SAO RAFAEL | logradouro_cep | 1 |
| JARDIM SAO RAFAEL | numero_exato | 17 |
| JARDIM SO CARLOS | numero_exato | 2 |
| JARDIM SOCIAL BELVEDERE | logradouro_cep | 13 |
| JARDIM SOCIAL BELVEDERE | nao_localizado | 1 |
| JARDIM SOCIAL BELVEDERE | numero_exato | 119 |
| JARDIM SOCIAL BICAO | cep | 1 |
| JARDIM SOCIAL BICAO | logradouro_cep | 2 |
| JARDIM SOCIAL PESIDENTE COLLOR | cep | 1 |
| JARDIM SOCIAL PRESIDENTE COLLOR | cep | 11 |
| JARDIM SOCIAL PRESIDENTE COLLOR | logradouro_cep | 39 |
| JARDIM SOCIAL PRESIDENTE COLLOR | nao_localizado | 6 |
| JARDIM SOCIAL PRESIDENTE COLLOR | numero_exato | 174 |
| JARDIM STA HELENA | cep | 1 |
| JARDIM STA MARIA I | cep | 1 |
| JARDIM STA PAULA | numero_exato | 1 |
| JARDIM TABA YACI | cep | 1 |
| JARDIM TABA YACY | cep | 1 |
| JARDIM TABAIACI | cep | 1 |
| JARDIM TAITI | logradouro_cep | 1 |
| JARDIM TAITI | numero_exato | 2 |
| JARDIM TANGARA | cep | 117 |
| JARDIM TANGARA | logradouro_cep | 79 |
| JARDIM TANGARA | nao_localizado | 5 |
| JARDIM TANGARA | numero_exato | 338 |
| JARDIM TIJUCA | logradouro_cep | 2 |
| JARDIM TIJUCA | numero_exato | 40 |
| JARDIM VENEZA | cep | 15 |
| JARDIM VENEZA | logradouro_cep | 1 |
| JARDIM VENEZA | numero_exato | 19 |
| JARDIM ZAVAGLIA | numero_exato | 1 |
| JARDIN PAULISTANO | cep | 1 |
| JARDIN SANTA FELICIA | numero_exato | 1 |
| JD ACAPULCO | cep | 1 |
| JD ALVORADA | cep | 1 |
| JD ALVORADA | logradouro_cep | 1 |
| JD BANDEIRANTES | cep | 2 |
| JD BANDEIRANTES | numero_exato | 2 |
| JD BEATRIZ | cep | 3 |
| JD BEATRIZ | numero_exato | 3 |
| JD BETANIA | numero_exato | 1 |
| JD BETHANIA | cep | 1 |
| JD BOTAFOGO | cep | 2 |
| JD BOTAFOGO | numero_exato | 2 |
| JD BRASIL | cep | 1 |
| JD BRASIL | logradouro_cep | 2 |
| JD BRASIL | numero_exato | 1 |
| JD CENTENARIO | cep | 1 |
| JD CENTENARIO | numero_exato | 2 |
| JD CRUZ DO SUL | cep | 1 |
| JD CRUZ DO SUL | logradouro_cep | 2 |
| JD CRUZ DO SUL | numero_exato | 2 |
| JD CRUZEIRO DO SUL | cep | 34 |
| JD CRUZEIRO DO SUL | logradouro_cep | 5 |
| JD CRUZEIRO DO SUL | numero_exato | 25 |
| JD CRUZEIRO SUL | cep | 4 |
| JD CRUZEIRO SUL | numero_exato | 5 |
| JD DAS TORRES | cep | 2 |
| JD DONA FRANCISCA | cep | 3 |
| JD DONA FRANCISCA | numero_exato | 1 |
| JD DOS COQUEIROS | cep | 2 |
| JD DOS COQUEIROS | numero_exato | 2 |
| JD EMBARE | numero_exato | 1 |
| JD FRANCISCA | cep | 1 |
| JD GIBERTONI | numero_exato | 1 |
| JD GONZAGA | numero_exato | 1 |
| JD GUANABARA | numero_exato | 1 |
| JD HIKARE | numero_exato | 3 |
| JD IPANEMA | numero_exato | 2 |
| JD ITARARE | cep | 1 |
| JD JOCKEI CLUB | logradouro_cep | 1 |
| JD JOCKEI CLUB | numero_exato | 1 |
| JD JOCKEY CLUB | cep | 2 |
| JD JOCKEY CLUB | logradouro_cep | 1 |
| JD JOCKEY CLUB | numero_exato | 3 |
| JD JOCKEY CLUBE | logradouro_cep | 1 |
| JD JOKEI CLUBE | numero_exato | 1 |
| JD LUTFALA | cep | 1 |
| JD LUTFALLA | cep | 1 |
| JD LUTFALLA | logradouro_cep | 1 |
| JD LUTFALLA | numero_exato | 2 |
| JD MACARENCO | cep | 1 |
| JD MACARENGO | cep | 2 |
| JD MACARENGO | logradouro_cep | 1 |
| JD MARACANA | logradouro_cep | 1 |
| JD MARACANA | numero_exato | 1 |
| JD MEDEIROS | cep | 1 |
| JD MERCEDES | cep | 2 |
| JD MERCEDES | numero_exato | 1 |
| JD MONIQUE | cep | 1 |
| JD MONIQUE | numero_exato | 1 |
| JD MONSENHOR | cep | 1 |
| JD MONTE CARLO | cep | 2 |
| JD MONTE CARLO | numero_exato | 1 |
| JD MUNIQUE | cep | 4 |
| JD MUNIQUE | logradouro_cep | 1 |
| JD MUNIQUE | numero_exato | 1 |
| JD MUNIQUIE | cep | 1 |
| JD N S APARECIDA | cep | 1 |
| JD N S APARECIDA | numero_exato | 1 |
| JD N SAO CARLOS | cep | 1 |
| JD N STA PAULA | cep | 1 |
| JD NOSSA SENHORA APARECIDA | numero_exato | 1 |
| JD NOVA SANTA PAULA | cep | 1 |
| JD NOVA SANTA PAULA | numero_exato | 3 |
| JD NOVA SAO CARLOS | cep | 4 |
| JD NOVA SAO CARLOS | nao_localizado | 1 |
| JD NOVA SAO CARLOS | numero_exato | 4 |
| JD NOVA STA PAULA | logradouro_cep | 1 |
| JD NOVO HORIZONTE | cep | 3 |
| JD NOVO HORIZONTE | logradouro_cep | 1 |
| JD NV SANTA PAULA | numero_exato | 1 |
| JD NV STA PAULA | numero_exato | 1 |
| JD PACAEMBU | cep | 1 |
| JD PACAEMBU | numero_exato | 8 |
| JD PARAISO | cep | 1 |
| JD PARAISO | numero_exato | 5 |
| JD PAULISTA | nao_localizado | 1 |
| JD PAULISTA | numero_exato | 1 |
| JD PAULISTANO | cep | 2 |
| JD PAULISTANO | logradouro_cep | 1 |
| JD PAULISTANO | numero_exato | 4 |
| JD PLANALTO PARAISO | numero_exato | 1 |
| JD PQ SANTA FELICIA | logradouro_cep | 1 |
| JD RICCETTI | cep | 1 |
| JD RICETTI | cep | 3 |
| JD RICETTI | numero_exato | 2 |
| JD ROMEU SANTINI | cep | 1 |
| JD S CARLOS | cep | 1 |
| JD S CARLOS | logradouro_cep | 1 |
| JD S J BATISTA | numero_exato | 1 |
| JD SANTA FELICIA | cep | 7 |
| JD SANTA FELICIA | logradouro_cep | 4 |
| JD SANTA FELICIA | numero_exato | 9 |
| JD SANTA FELICIDADE | cep | 1 |
| JD SANTA MARIA I | logradouro_cep | 1 |
| JD SANTA MARIA II | cep | 1 |
| JD SANTA PAULA | cep | 1 |
| JD SANTA PAULA | numero_exato | 3 |
| JD SANTA TEREZA | numero_exato | 1 |
| JD SAO CARLOS | cep | 3 |
| JD SAO CARLOS | logradouro_cep | 2 |
| JD SAO CARLOS | numero_exato | 5 |
| JD SAO GABRIEL | cep | 1 |
| JD SAO J.BATISTA | cep | 1 |
| JD SAO JOAO BATISTA | cep | 3 |
| JD SAO JOAO BATISTA | logradouro_cep | 2 |
| JD SAO JOAO BATISTA | numero_exato | 3 |
| JD SAO PAULO | cep | 11 |
| JD SAO PAULO | logradouro_cep | 4 |
| JD SAO PAULO | numero_exato | 5 |
| JD SAO RAFAEL | cep | 2 |
| JD SOCIAL ANTENOR GARCIA | logradouro_cep | 1 |
| JD STA FELICIA | cep | 2 |
| JD STA FELICIA | numero_exato | 2 |
| JD STA HELENA | cep | 1 |
| JD STA MARIA II | logradouro_cep | 1 |
| JD STA PAULA | cep | 1 |
| JD STA PAULA | numero_exato | 2 |
| JD TANGARA | cep | 3 |
| JD TANGARA | nao_localizado | 1 |
| JD TANGARA | numero_exato | 3 |
| JD. ACAPULCO | cep | 1 |
| JD. AGUA VERMELHA | cep | 1 |
| JD. BANDEIRANTES | cep | 1 |
| JD. BANDEIRANTES | numero_exato | 4 |
| JD. BEATRIZ | numero_exato | 2 |
| JD. BELVEDERE | cep | 1 |
| JD. BETANIA | logradouro_cep | 1 |
| JD. CRUZEIRO DO SUL | cep | 4 |
| JD. CRUZEIRO DO SUL | numero_exato | 8 |
| JD. D. FRANCISCA | cep | 1 |
| JD. DONA FRANCISCA | numero_exato | 1 |
| JD. GIBERTONI | numero_exato | 1 |
| JD. HAWAY | numero_exato | 1 |
| JD. HIKARE | cep | 1 |
| JD. INDUSTRIAL | numero_exato | 1 |
| JD. IPANEMA | numero_exato | 2 |
| JD. ITAMARATI | cep | 1 |
| JD. JOCKEY CLUB | logradouro_cep | 1 |
| JD. JOCKEY CLUB | nao_localizado | 1 |
| JD. JOCKEY CLUB | numero_exato | 1 |
| JD. LUTFALLA | cep | 1 |
| JD. MACARENGO | numero_exato | 1 |
| JD. MERCEDES | cep | 1 |
| JD. N.SRA. APARECIDA | cep | 1 |
| JD. NOVA SANTA PAULA | cep | 1 |
| JD. NOVA SANTA PAULA | numero_exato | 1 |
| JD. NOVA SAO CARLOS | cep | 1 |
| JD. NOVA SAO CARLOS | numero_exato | 1 |
| JD. NOVO HORIZONTE | cep | 2 |
| JD. PACAEMBU | numero_exato | 3 |
| JD. PARAISO | cep | 1 |
| JD. PAULISTA | numero_exato | 1 |
| JD. PAULISTANO | numero_exato | 3 |
| JD. RICETTI | cep | 1 |
| JD. RICETTI | logradouro_cep | 1 |
| JD. SANTA FELICIA | cep | 1 |
| JD. SANTA FELICIA | logradouro_cep | 1 |
| JD. SANTA FELICIA | numero_exato | 1 |
| JD. SANTA MARIA II | logradouro_cep | 1 |
| JD. SANTA PAULA | cep | 2 |
| JD. SAO CARLOS | numero_exato | 1 |
| JD. SAO JOAO BATISTA | cep | 1 |
| JD. SAO JOAO BATISTA | logradouro_cep | 1 |
| JD. SAO JOAO BATISTA | numero_exato | 2 |
| JD. SAO PAULO | cep | 1 |
| JD. SAO PAULO | numero_exato | 2 |
| JD. SOCIAL BELVEDERE | logradouro_cep | 1 |
| JD. SOCIAL BICAO | cep | 1 |
| JD. STA FELICIA | logradouro_cep | 2 |
| JD. TANGARA | cep | 1 |
| JD. TANGARA | numero_exato | 1 |
| JD.ACAPULCO | logradouro_cep | 1 |
| JD.ALVORADA | numero_exato | 1 |
| JD.BEATRIZ | logradouro_cep | 1 |
| JD.BOTAFOGO | cep | 1 |
| JD.CRUZ DO SUL | cep | 1 |
| JD.CRUZ DO SUL | numero_exato | 2 |
| JD.CRUZ.DO SUL | cep | 2 |
| JD.CRUZ.DO SUL | numero_exato | 1 |
| JD.CRUZEIRO DO SUL | logradouro_cep | 2 |
| JD.CRUZEIRO DO SUL | numero_exato | 3 |
| JD.DONA FRANCISCA | cep | 1 |
| JD.GIBERTONI | cep | 1 |
| JD.JOCKEY CLUB | cep | 1 |
| JD.JOCKEY CLUB | numero_exato | 1 |
| JD.MACARENGO | logradouro_cep | 1 |
| JD.MUNIQUE | logradouro_cep | 1 |
| JD.N.S.PAULA | cep | 1 |
| JD.NOVA SANTA PAULA | cep | 1 |
| JD.NOVA SANTA PAULA | numero_exato | 1 |
| JD.PAULISTANO | numero_exato | 2 |
| JD.S.GABRIEL | cep | 1 |
| JD.SANTA FELICIA | cep | 3 |
| JD.SANTA FELICIA | logradouro_cep | 2 |
| JD.SANTA FELICIA | numero_exato | 4 |
| JD.SANTA HELENA | cep | 1 |
| JD.SANTA MONICA | numero_exato | 1 |
| JD.SAO CARLOS V | cep | 1 |
| JD.SAO PAULO | cep | 1 |
| JD.SAO PAULO | numero_exato | 3 |
| JD.STA FELICIA | cep | 1 |
| JD.TANGARA | cep | 1 |
| JDM CRUZEIRO DO SUL | cep | 1 |
| JDM NOVA S CARLOS | cep | 1 |
| JDM SAO PAULO | numero_exato | 1 |
| JDM STA FELICIA | cep | 1 |
| JOCKEI CLUB A | numero_exato | 1 |
| JOCKEY CLUB | logradouro_cep | 3 |
| JOCKEY CLUB | numero_exato | 1 |
| JOCKEY CLUBE | numero_exato | 3 |
| JOKEI CLUB | numero_exato | 1 |
| JOQUEI CLUB | logradouro_cep | 1 |
| JOQUEI CLUBE | nao_localizado | 1 |
| Jardim Itarare | logradouro_cep | 1 |
| Jardim Mercedes | cep | 1 |
| Jardim Sao Joao Batista | cep | 1 |
| Jd Belvedere | cep | 1 |
| Joao tavoni | cep | 1 |
| L H SAO CARLOS I | numero_exato | 1 |
| LOT HABITACIONAL SAO CARLOS 2 | cep | 1 |
| LOT INT SOCIAL RESID ITATIAIA | cep | 1 |
| LOT MONTE EVEREST | cep | 1 |
| LOT MUNIC SAO CARLOS 3 | numero_exato | 1 |
| LOT MUNICIPAL S CARLOS 3 | numero_exato | 1 |
| LOT MUNICIPAL SAO CARLOS 3 | numero_exato | 1 |
| LOT PARQUE FABER | cep | 2 |
| LOT PQ FABER | cep | 1 |
| LOT S CAR IV | numero_exato | 1 |
| LOT SAO CARLOS V | cep | 1 |
| LOT. SAO CARLOS  I I I | cep | 1 |
| LOT. SAO CARLOS VI | cep | 1 |
| LOT.HAB.SAO CARLOS 1 | cep | 1 |
| LOT.JD.DE CRESCI | cep | 1 |
| LOT.SAO CARLOS II | numero_exato | 1 |
| LOT.SAO CARLOS V | cep | 1 |
| LOTE ANTENOR G FERREIRA | cep | 1 |
| LOTEAM. APORA DE SAO FERNANDO | cep | 1 |
| LOTEAM. S.CARLOS II | numero_exato | 1 |
| LOTEAMENTO ALBERTINI | cep | 6 |
| LOTEAMENTO ALBERTINI | numero_exato | 16 |
| LOTEAMENTO ARACE DE SANTO ANTONIO | cep | 1 |
| LOTEAMENTO ARACE DE SANTO ANTONIO I | cep | 5 |
| LOTEAMENTO ARACE DE SANTO ANTONIO I | logradouro_cep | 3 |
| LOTEAMENTO ARACE DE SANTO ANTONIO I | nao_localizado | 2 |
| LOTEAMENTO ARACE DE SANTO ANTONIO I | numero_exato | 2 |
| LOTEAMENTO ARACE DE SANTO ANTONIO II | cep | 3 |
| LOTEAMENTO ARACE DE SANTO ANTONIO II | logradouro_cep | 9 |
| LOTEAMENTO ARACE DE SANTO ANTONIO II | nao_localizado | 1 |
| LOTEAMENTO ARONA | logradouro_cep | 1 |
| LOTEAMENTO HAB SAO CARLOS I | numero_exato | 1 |
| LOTEAMENTO HABITACIONAL SAO CARLOS | logradouro_cep | 1 |
| LOTEAMENTO HABITACIONAL SAO CARLOS 1 | cep | 37 |
| LOTEAMENTO HABITACIONAL SAO CARLOS 1 | logradouro_cep | 42 |
| LOTEAMENTO HABITACIONAL SAO CARLOS 1 | numero_exato | 144 |
| LOTEAMENTO HABITACIONAL SAO CARLOS 2 | cep | 8 |
| LOTEAMENTO HABITACIONAL SAO CARLOS 2 | logradouro_cep | 16 |
| LOTEAMENTO HABITACIONAL SAO CARLOS 2 | numero_exato | 58 |
| LOTEAMENTO HABITACIONAL SAO CARLOS I | cep | 1 |
| LOTEAMENTO HABITACIONAL SAO CARLOS I | numero_exato | 4 |
| LOTEAMENTO HABITACIONAL SAO CARLOS II | logradouro_cep | 1 |
| LOTEAMENTO JARDIM VISTA ALEGRE | numero_exato | 1 |
| LOTEAMENTO MUNICIPAL SAO CARLOS 3 | cep | 13 |
| LOTEAMENTO MUNICIPAL SAO CARLOS 3 | logradouro_cep | 11 |
| LOTEAMENTO MUNICIPAL SAO CARLOS 3 | numero_exato | 111 |
| LOTEAMENTO MUNICIPAL SAO CARLOS 4 | logradouro_cep | 2 |
| LOTEAMENTO MUNICIPAL SAO CARLOS 4 | numero_exato | 33 |
| LOTEAMENTO RECREIO CAMPESTRE | nao_localizado | 6 |
| LOTEAMENTO RESIDENCIAL EDUARDO ABDELNUR | cep | 3 |
| LOTEAMENTO RESIDENCIAL EDUARDO ABDELNUR | logradouro_cep | 12 |
| LOTEAMENTO RESIDENCIAL EDUARDO ABDELNUR | nao_localizado | 1 |
| LOTEAMENTO RESIDENCIAL EDUARDO ABDELNUR | numero_exato | 213 |
| LOTEAMENTO RESIDENCIAL EDUARDO ABDELNUR II | cep | 3 |
| LOTEAMENTO RESIDENCIAL IPE-MIRIM | nao_localizado | 2 |
| LOTEAMENTO RESIDENCIAL VIDA NOVA SAO CARLOS | cep | 8 |
| LOTEAMENTO RESIDENCIAL VIDA NOVA SAO CARLOS | logradouro_cep | 1 |
| LOTEAMENTO RESIDENCIAL VIDA NOVA SAO CARLOS | nao_localizado | 5 |
| LOTEAMENTO RESIDENCIAL VIDA NOVA SAO CARLOS | numero_exato | 19 |
| LOTEAMENTO SAO CARLOS 3 | numero_exato | 2 |
| LOTEAMENTO SAO CARLOS CLUB | numero_exato | 14 |
| LOTEAMENTO SAO CARLOS VIII | cep | 1 |
| LOTEAMENTO SAO CARLOS VIII | numero_exato | 1 |
| LOTEAMENTO SAO FERNANDO | cep | 1 |
| LOTEAMENTO SOCIAL | cep | 1 |
| LOTEAMENTO SOCIAL ANTENOR GARCIA | cep | 31 |
| LOTEAMENTO SOCIAL ANTENOR GARCIA | logradouro_cep | 47 |
| LOTEAMENTO SOCIAL ANTENOR GARCIA | numero_exato | 159 |
| LOTEAMENTO SOCIAL DOM CONSTANTINO AMSTALDEN | logradouro_cep | 1 |
| LOTEAMENTO SOCIAL SAO CARLOS VIII | numero_exato | 1 |
| LOTEAMENTO TUTOYA DO VALE | logradouro_cep | 6 |
| LOTEAMENTO TUTOYA DO VALE | numero_exato | 29 |
| LT MUN SAO CARLOS 3 | numero_exato | 1 |
| LUTFALLA II | numero_exato | 1 |
| M STELLA FAGA | numero_exato | 1 |
| MARIA E FAGA | cep | 1 |
| MARIA ESTELA FAGA | cep | 1 |
| MARIA ESTELA FAGA | logradouro_cep | 1 |
| MARIA ESTELA FAGA | numero_exato | 1 |
| MARIA STELA FAGA | numero_exato | 1 |
| MARIA STELLA FAGA | numero_exato | 3 |
| MATADOURO | cep | 1 |
| MERCADO | cep | 1 |
| MIRANTE DA BELA VISTA | logradouro_cep | 8 |
| MIRANTE DA BELA VISTA | numero_exato | 40 |
| MONJOLINHO | cep | 18 |
| MONJOLINHO | logradouro_cep | 4 |
| MONJOLINHO | nao_localizado | 17 |
| MONJOLINO | cep | 1 |
| MONTE ALEGRE | nao_localizado | 1 |
| MONTE ALTO | cep | 1 |
| MONTE CARLO | cep | 1 |
| MONTE CARLO | numero_exato | 1 |
| MORADA DOS DEUS | cep | 1 |
| MORADA DOS DEUSES | cep | 11 |
| MORADA DOS DEUSES | logradouro_cep | 8 |
| MORADA DOS DEUSES | nao_localizado | 24 |
| MORADA DOS DEUSES | numero_exato | 3 |
| MORADAS SAO CARLOS I | numero_exato | 1 |
| MORADAS SAO CARLOS II | logradouro_cep | 2 |
| MORADAS SAO CARLOS III | logradouro_cep | 2 |
| MORADO DOS DEUSES | numero_exato | 1 |
| MORUMBI | logradouro_cep | 1 |
| N S DE FATIMA | numero_exato | 1 |
| N.R. CASTELO BRANCO | nao_localizado | 1 |
| N.R.S.VILARI | cep | 1 |
| N.RES.CASTELO BRANCO | numero_exato | 1 |
| NERY | logradouro_cep | 1 |
| NIAGARA | cep | 1 |
| NOVA ESTANCIA | cep | 1 |
| NOVA ESTANCIA | numero_exato | 5 |
| NOVA SANTA PAULA | numero_exato | 4 |
| NOVA SAO CARLOS | numero_exato | 1 |
| NOVA STA PAULA | cep | 1 |
| NOVO HORIZONTE | cep | 4 |
| NU R CAS BRANCO | numero_exato | 1 |
| NUC.RES.SIL VILARI | numero_exato | 1 |
| NUCLEO RES. SILVIO VILLARI | logradouro_cep | 1 |
| NUCLEO RESIDENCIAL | logradouro_cep | 1 |
| NUCLEO RESIDENCIAL CASTELO BRANCO | logradouro_cep | 8 |
| NUCLEO RESIDENCIAL CASTELO BRANCO | nao_localizado | 1 |
| NUCLEO RESIDENCIAL CASTELO BRANCO | numero_exato | 37 |
| NUCLEO RESIDENCIAL SILVIO VILARI | cep | 14 |
| NUCLEO RESIDENCIAL SILVIO VILARI | logradouro_cep | 57 |
| NUCLEO RESIDENCIAL SILVIO VILARI | numero_exato | 236 |
| NUCLEO RESIDENCIAL.SILVIO VILARI | logradouro_cep | 1 |
| NUCLEO RESL SILVIO VILARI | numero_exato | 1 |
| Novo Mundo | cep | 1 |
| OESTE | cep | 1 |
| P SANTA FELICIA | logradouro_cep | 1 |
| P. FLORESTAL ERVA II | cep | 1 |
| P.IND.MIGUEL ABDELN | numero_exato | 1 |
| PACAEMBU | numero_exato | 1 |
| PARQ S FELICIA JARD | cep | 1 |
| PARQ STA FELICIA | cep | 1 |
| PARQ. ARNOLD SHIMID | cep | 1 |
| PARQUE  SABARA | nao_localizado | 1 |
| PARQUE ARNOLD SCHIMID | cep | 2 |
| PARQUE ARNOLD SCHIMID | numero_exato | 1 |
| PARQUE ARNOLD SCHIMIDIT | cep | 3 |
| PARQUE ARNOLD SCHIMIDT | cep | 98 |
| PARQUE ARNOLD SCHIMIDT | logradouro_cep | 26 |
| PARQUE ARNOLD SCHIMIDT | nao_localizado | 2 |
| PARQUE ARNOLD SCHIMIDT | numero_exato | 88 |
| PARQUE ARNOLD SCHIMIT | cep | 2 |
| PARQUE ARNOLD SCHIMITH | numero_exato | 1 |
| PARQUE ARNOLD SCHMID | nao_localizado | 1 |
| PARQUE ARNOLD SHIMID | numero_exato | 1 |
| PARQUE BELVEDERE | cep | 1 |
| PARQUE BELVEDERE | logradouro_cep | 2 |
| PARQUE BELVEDERE | nao_localizado | 1 |
| PARQUE BELVEDERE | numero_exato | 15 |
| PARQUE DELTA | cep | 17 |
| PARQUE DELTA | logradouro_cep | 12 |
| PARQUE DELTA | numero_exato | 122 |
| PARQUE DELTA-1- | cep | 1 |
| PARQUE DO ESPRAIADO | nao_localizado | 1 |
| PARQUE DOS FLAMBOYANT | cep | 6 |
| PARQUE DOS FLAMBOYANT | logradouro_cep | 4 |
| PARQUE DOS FLAMBOYANT | numero_exato | 13 |
| PARQUE DOS TIMBURIS | cep | 1 |
| PARQUE DOS TIMBURIS | logradouro_cep | 24 |
| PARQUE DOS TIMBURIS | nao_localizado | 2 |
| PARQUE DOS TIMBURIS | numero_exato | 38 |
| PARQUE DOURADINHO | numero_exato | 1 |
| PARQUE ECO-TEC DAMHA I SAO CARLOS | nao_localizado | 1 |
| PARQUE ECOLOGICO | cep | 2 |
| PARQUE ECOLOGICO ESPORTIVO DAMHA | cep | 1 |
| PARQUE ECOTEC DAMHA I | logradouro_cep | 1 |
| PARQUE ESPRAIADO | logradouro_cep | 2 |
| PARQUE ESPRAIADO | nao_localizado | 26 |
| PARQUE ESTANCIA SUICA | logradouro_cep | 1 |
| PARQUE ESTANCIA SUICA | numero_exato | 3 |
| PARQUE FABBER | logradouro_cep | 1 |
| PARQUE FABER | cep | 35 |
| PARQUE FABER | logradouro_cep | 15 |
| PARQUE FABER | nao_localizado | 3 |
| PARQUE FABER | numero_exato | 5 |
| PARQUE FABER CASTEL | cep | 4 |
| PARQUE FABER CASTEL I | logradouro_cep | 1 |
| PARQUE FABER CASTELL | cep | 1 |
| PARQUE FABER CASTELL | logradouro_cep | 1 |
| PARQUE FABER CASTELL I | cep | 105 |
| PARQUE FABER CASTELL I | logradouro_cep | 167 |
| PARQUE FABER CASTELL I | nao_localizado | 126 |
| PARQUE FABER CASTELL I | numero_exato | 189 |
| PARQUE FABER CASTELL II | logradouro_cep | 2 |
| PARQUE FABER CASTELL II | nao_localizado | 22 |
| PARQUE FABER I | cep | 3 |
| PARQUE FABER I | logradouro_cep | 1 |
| PARQUE FABER II | logradouro_cep | 1 |
| PARQUE FABER-CASTELL II | nao_localizado | 1 |
| PARQUE FABER-CASTELL III | cep | 1 |
| PARQUE FEHER | logradouro_cep | 1 |
| PARQUE FEHR | cep | 80 |
| PARQUE FEHR | logradouro_cep | 9 |
| PARQUE FEHR | numero_exato | 191 |
| PARQUE FELICIA JARDIM | logradouro_cep | 1 |
| PARQUE FHER | numero_exato | 2 |
| PARQUE FLORESTAL ERVA II | cep | 1 |
| PARQUE INDUSTRIAL | cep | 31 |
| PARQUE INDUSTRIAL | logradouro_cep | 24 |
| PARQUE INDUSTRIAL | nao_localizado | 10 |
| PARQUE INDUSTRIAL | numero_exato | 144 |
| PARQUE INDUSTRIAL GLEBA | numero_exato | 1 |
| PARQUE INSTANCIA SUICA | numero_exato | 1 |
| PARQUE ITAIPU | cep | 41 |
| PARQUE ITAIPU | logradouro_cep | 4 |
| PARQUE ITAIPU | numero_exato | 3 |
| PARQUE JARDIM SANTA FELICIA | logradouro_cep | 1 |
| PARQUE JARDIM SANTA FELICIA | numero_exato | 1 |
| PARQUE NOVO MUNDO | cep | 6 |
| PARQUE NOVO MUNDO | logradouro_cep | 21 |
| PARQUE NOVO MUNDO | nao_localizado | 1 |
| PARQUE NOVO MUNDO | numero_exato | 122 |
| PARQUE PARAISO | cep | 1 |
| PARQUE PARAISO | logradouro_cep | 4 |
| PARQUE PARAISO | nao_localizado | 4 |
| PARQUE PARAISO | numero_exato | 27 |
| PARQUE PRIMAVERA | cep | 1 |
| PARQUE PRIMAVERA | logradouro_cep | 8 |
| PARQUE PRIMAVERA | numero_exato | 67 |
| PARQUE RES. MARIA ESTELA FAGA | cep | 1 |
| PARQUE RESIDENCIA MARIA STELLA FAGA | logradouro_cep | 1 |
| PARQUE RESIDENCIAL DAMHA | numero_exato | 2 |
| PARQUE RESIDENCIAL DAMHA III | numero_exato | 1 |
| PARQUE RESIDENCIAL DOURADINHO | cep | 1 |
| PARQUE RESIDENCIAL DOURADINHO | numero_exato | 3 |
| PARQUE RESIDENCIAL MARIA STELLA FAGA | cep | 21 |
| PARQUE RESIDENCIAL MARIA STELLA FAGA | logradouro_cep | 13 |
| PARQUE RESIDENCIAL MARIA STELLA FAGA | numero_exato | 188 |
| PARQUE SABARA | cep | 104 |
| PARQUE SABARA | nao_localizado | 29 |
| PARQUE SABARA | numero_exato | 1 |
| PARQUE SABARA/VILA NERY | numero_exato | 1 |
| PARQUE SANTA FELICIA | cep | 4 |
| PARQUE SANTA FELICIA | logradouro_cep | 8 |
| PARQUE SANTA FELICIA | nao_localizado | 1 |
| PARQUE SANTA FELICIA | numero_exato | 17 |
| PARQUE SANTA FELICIA JARDIM | cep | 165 |
| PARQUE SANTA FELICIA JARDIM | logradouro_cep | 169 |
| PARQUE SANTA FELICIA JARDIM | nao_localizado | 17 |
| PARQUE SANTA FELICIA JARDIM | numero_exato | 801 |
| PARQUE SANTA MARTA | cep | 36 |
| PARQUE SANTA MARTA | logradouro_cep | 2 |
| PARQUE SANTA MARTA | numero_exato | 62 |
| PARQUE SANTA MARTHA | cep | 1 |
| PARQUE SANTA MONICA | cep | 152 |
| PARQUE SANTA MONICA | logradouro_cep | 55 |
| PARQUE SANTA MONICA | numero_exato | 90 |
| PARQUE SAO JOSE | cep | 6 |
| PARQUE SAO JOSE | logradouro_cep | 19 |
| PARQUE SAO JOSE | nao_localizado | 27 |
| PARQUE SAO JOSE | numero_exato | 16 |
| PARQUE SIISI | cep | 1 |
| PARQUE SISI | cep | 4 |
| PARQUE SISI | logradouro_cep | 9 |
| PARQUE SISI | numero_exato | 138 |
| PARQUE STA FELICIA | cep | 1 |
| PARQUE STA FELICIA JARDIM | cep | 1 |
| PARQUE TECNOLOGICO | cep | 23 |
| PARQUE TECNOLOGICO | nao_localizado | 6 |
| PARQUE TECNOLOGICO DAMHA 1 | nao_localizado | 1 |
| PARQUE TECNOLOGICO DAMHA I | numero_exato | 1 |
| PARQUE TECNOLOGICO DAMHA I SAO CARLOS | cep | 4 |
| PARQUE TECNOLOGICO DAMHA I SAO CARLOS | logradouro_cep | 21 |
| PARQUE TECNOLOGICO DAMHA I SAO CARLOS | nao_localizado | 18 |
| PARQUE TECNOLOGICO DAMHA I SAO CARLOS | numero_exato | 124 |
| PARQUE TECNOLOGICO DAMHA II SAO CARLOS | cep | 1 |
| PARQUE TECNOLOGICO DAMHA II SAO CARLOS | nao_localizado | 8 |
| PARQUE TECNOLOGICO DAMHA SAO CARLOS | nao_localizado | 1 |
| PARQUE VALE DO UIRAPURU | logradouro_cep | 1 |
| PARQUE VALE DO UIRAPURU | nao_localizado | 3 |
| PARQUES RESIDENCIAL MARIA ESTELLA FAGA | numero_exato | 1 |
| PDS SANTA HELENA | cep | 17 |
| PDS SANTA HELENA | logradouro_cep | 3 |
| PLANALTO PARAISO | cep | 32 |
| PLANALTO PARAISO | logradouro_cep | 92 |
| PLANALTO PARAISO | nao_localizado | 2 |
| PLANALTO PARAISO | numero_exato | 158 |
| PONTE ALTA | cep | 1 |
| PORTAL DO SOL | cep | 27 |
| PORTAL DO SOL | logradouro_cep | 3 |
| PORTAL DO SOL | numero_exato | 51 |
| PORTAL DO VALE | cep | 1 |
| PQ A SCHIMIDT | numero_exato | 2 |
| PQ A SCHMID | cep | 1 |
| PQ ARNOLD SCHIMDT | cep | 1 |
| PQ ARNOLD SCHIMID | cep | 1 |
| PQ ARNOLD SCHIMID | numero_exato | 1 |
| PQ ARNOLD SCHIMIDT | cep | 2 |
| PQ ARNOLD SCHIMIDT | nao_localizado | 1 |
| PQ ARNOLD SCHIMIDT | numero_exato | 2 |
| PQ DELTA | numero_exato | 1 |
| PQ ECO TEC DAMHA II S CARLOS | nao_localizado | 1 |
| PQ ESTANCIA SUICA | numero_exato | 2 |
| PQ FABER | cep | 2 |
| PQ FABER CASTELL | nao_localizado | 1 |
| PQ FABER CASTELL I | cep | 1 |
| PQ INDUSTRIAL | cep | 1 |
| PQ INDUSTRIAL | numero_exato | 1 |
| PQ ITAIPU | cep | 3 |
| PQ NOVA ESTANCIA | numero_exato | 1 |
| PQ PRIMAVERA | numero_exato | 1 |
| PQ RES MARIA S.FAGA | logradouro_cep | 1 |
| PQ RES MARIA STELLA FAGA | numero_exato | 1 |
| PQ SABARA | nao_localizado | 1 |
| PQ SAMAMBAIA | cep | 1 |
| PQ SANTA FELICIA | cep | 1 |
| PQ SANTA FELICIA JARDIM | numero_exato | 1 |
| PQ SAO JOSE | cep | 1 |
| PQ STA FELIC JD | numero_exato | 1 |
| PQ STA FELICIA JD | cep | 2 |
| PQ STA FELICIA JD | logradouro_cep | 2 |
| PQ STA FELICIA JD | numero_exato | 1 |
| PQ VALE DO UIRAPURU | logradouro_cep | 2 |
| PQ. ARNOLD  SCHIMIDT | cep | 1 |
| PQ. ARNOLD SCHIMIDT | cep | 1 |
| PQ. ARNOLD SCHIMIDT | numero_exato | 1 |
| PQ. FABER | cep | 1 |
| PQ. FABER | logradouro_cep | 1 |
| PQ. SANTA FELICIA | cep | 1 |
| PQ. SANTA FELICIA JD | numero_exato | 1 |
| PQ.ARNOLD SCHIMIDT | numero_exato | 1 |
| PQ.ESTANCIA SUICA | logradouro_cep | 1 |
| PQ.ESTANCIA SUICA | numero_exato | 2 |
| PQ.JD.SANTA FELICIA | numero_exato | 1 |
| PQ.RES.MARIA S.FAGA | cep | 1 |
| PQ.RES.MARIA S.FAGA | numero_exato | 1 |
| PQ.SANTA FELICIA JD. | cep | 1 |
| PQ.SANTA MARTA | numero_exato | 1 |
| PQ.STA. MONICA | logradouro_cep | 1 |
| PQUE DELTA | numero_exato | 1 |
| PQUE FABER | cep | 1 |
| PQUE R M S FAGA | logradouro_cep | 1 |
| PQUE. MARIA ESTELA FAGA | numero_exato | 1 |
| PRACA ITALIA | logradouro_cep | 1 |
| PRESIDENTE COLLOR DE MELLO | numero_exato | 1 |
| PROL DO JD DAS TORRES | cep | 1 |
| PROLONGAMENTO AZULVILLE | numero_exato | 1 |
| PROLONGAMENTO DO JARDIM DAS TORRES | cep | 1 |
| PRQ A SCHIMIDT | numero_exato | 1 |
| PRQ ARNALD SCHIMIDT | numero_exato | 1 |
| PRQ ARNOLD SCHIMIDT | numero_exato | 1 |
| PRQ FABER | cep | 2 |
| PRQ IND M ABDELNUR | numero_exato | 1 |
| PRQ INDUSTRIAL | numero_exato | 1 |
| PRQ SAO JOSE | cep | 1 |
| PRQ STA FELICIA | numero_exato | 1 |
| PRQ STA FELICIA JD | cep | 1 |
| PRQ. ARNALD SCHIMIDT | numero_exato | 1 |
| PRQ. ARNOLD SCHIMID | cep | 1 |
| PRQ. ARNOLD SCHIMIDT | cep | 1 |
| PRQ. ESTANCIA SUICA | cep | 1 |
| PRQ. SANTA FELICIA | numero_exato | 1 |
| Parque Ecologico | cep | 1 |
| Portal do Vale | cep | 1 |
| QUINTA DOS BURITIS | cep | 1 |
| QUINTA DOS BURITIS | nao_localizado | 19 |
| RANCHO VELHO | cep | 2 |
| REC S J TADEU | logradouro_cep | 2 |
| REC. S. J. TADEU | numero_exato | 1 |
| REC. SAO JUDAS TADEU | logradouro_cep | 1 |
| RECANTO DO JEQUITIBA - AGUA VERMELHA | cep | 1 |
| RECREIO BANDEIRANTES | numero_exato | 1 |
| RECREIO CAMPESTRE | cep | 2 |
| RECREIO CAMPESTRE | nao_localizado | 1 |
| RECREIO DE SAO JUDAS TADEU | logradouro_cep | 1 |
| RECREIO DOS BANDEIRANTES | logradouro_cep | 4 |
| RECREIO DOS BANDEIRANTES | numero_exato | 51 |
| RECREIO DOS BANDEIRANTES 2 | cep | 1 |
| RECREIO S J TADEU | logradouro_cep | 2 |
| RECREIO S JUDAS TADEU | numero_exato | 1 |
| RECREIO S. J.TADEU | logradouro_cep | 1 |
| RECREIO S.JUDAS TADEU | logradouro_cep | 3 |
| RECREIO SAO JUDAS TADEU | cep | 5 |
| RECREIO SAO JUDAS TADEU | logradouro_cep | 120 |
| RECREIO SAO JUDAS TADEU | numero_exato | 110 |
| RECREIO SO JUDAS TADEU | logradouro_cep | 1 |
| RECREIO SO JUDAS TADEU | numero_exato | 1 |
| REDENCAO | cep | 6 |
| REDENCAO | numero_exato | 1 |
| REDIDENCIAL ASTOLPHO LUIZ DO PRADO | numero_exato | 1 |
| REPRESA DO 29 | cep | 1 |
| RES DEP JOSE ZAVAGLIA | numero_exato | 1 |
| RES DOURADINHO | numero_exato | 1 |
| RES MAR ESTELLA FAG | numero_exato | 1 |
| RES MONS ROMEU TORTORELLI | cep | 1 |
| RES MONS ROMEU TORTORELLI | numero_exato | 2 |
| RES PRQ DOURADINHO | cep | 1 |
| RES. AMERICO ALVES MARGARIDO | cep | 1 |
| RES. ITAMARATI | cep | 1 |
| RES. ITAMARATI | numero_exato | 1 |
| RES. J. ZAVAGLIA | numero_exato | 1 |
| RES. SILVIO VILLARI | numero_exato | 1 |
| RES.ITAMARATI | cep | 2 |
| RESID ITAMARATI | nao_localizado | 2 |
| RESID. AMERICO ALVES MARGARIDO | numero_exato | 1 |
| RESID. BOSQUE DE SAO CARLOS | numero_exato | 2 |
| RESID. CONVIVIO DOM BOSCO | cep | 1 |
| RESID. DEPUTADO JOSE ZAVAGLIA | logradouro_cep | 1 |
| RESID. VILLAGE SAO CARLOS I | numero_exato | 1 |
| RESID.MONS.ROMEU TORTORELLI | numero_exato | 1 |
| RESIDENCIAL  ASTOLPHO LUIZ DO PRADO | cep | 4 |
| RESIDENCIAL  ASTOLPHO LUIZ DO PRADO | numero_exato | 14 |
| RESIDENCIAL AMERICO ALVES MARGARIDO | cep | 14 |
| RESIDENCIAL AMERICO ALVES MARGARIDO | logradouro_cep | 2 |
| RESIDENCIAL AMERICO ALVES MARGARIDO | nao_localizado | 1 |
| RESIDENCIAL AMERICO ALVES MARGARIDO | numero_exato | 134 |
| RESIDENCIAL ARCOVILLE | cep | 1 |
| RESIDENCIAL ARCOVILLE | logradouro_cep | 6 |
| RESIDENCIAL ARCOVILLE | numero_exato | 5 |
| RESIDENCIAL ASTOLPHO LUIS DO PRADO | cep | 1 |
| RESIDENCIAL ASTOLPHO LUIZ DO PRADO | cep | 23 |
| RESIDENCIAL ASTOLPHO LUIZ DO PRADO | logradouro_cep | 8 |
| RESIDENCIAL ASTOLPHO LUIZ DO PRADO | numero_exato | 85 |
| RESIDENCIAL AZULVILLE | cep | 1 |
| RESIDENCIAL AZULVILLE | numero_exato | 1 |
| RESIDENCIAL BOSQUE DE SAO CARLOS | numero_exato | 1 |
| RESIDENCIAL CASTELO BRANCO | numero_exato | 1 |
| RESIDENCIAL DEPUTADO JOSE ZAVAGLIA | cep | 26 |
| RESIDENCIAL DEPUTADO JOSE ZAVAGLIA | logradouro_cep | 13 |
| RESIDENCIAL DEPUTADO JOSE ZAVAGLIA | numero_exato | 191 |
| RESIDENCIAL DOURADINHO | numero_exato | 1 |
| RESIDENCIAL EDUARDO ABDELNUR | cep | 1 |
| RESIDENCIAL EDUARDO ABDELNUR | numero_exato | 1 |
| RESIDENCIAL ELDORADO | numero_exato | 32 |
| RESIDENCIAL ITAMARATI | cep | 55 |
| RESIDENCIAL ITAMARATI | logradouro_cep | 22 |
| RESIDENCIAL ITAMARATI | numero_exato | 182 |
| RESIDENCIAL ITMARATI | logradouro_cep | 1 |
| RESIDENCIAL JOSE ZAVAGLIA | cep | 1 |
| RESIDENCIAL MONSENHOR ROMEU TORTORELLI | cep | 14 |
| RESIDENCIAL MONSENHOR ROMEU TORTORELLI | logradouro_cep | 43 |
| RESIDENCIAL MONSENHOR ROMEU TORTORELLI | nao_localizado | 2 |
| RESIDENCIAL MONSENHOR ROMEU TORTORELLI | numero_exato | 248 |
| RESIDENCIAL PARATI | cep | 1 |
| RESIDENCIAL PARATI | logradouro_cep | 26 |
| RESIDENCIAL PARATI | nao_localizado | 10 |
| RESIDENCIAL PARATI | numero_exato | 26 |
| RESIDENCIAL PARQUE DOURADINHO | cep | 58 |
| RESIDENCIAL PARQUE DOURADINHO | logradouro_cep | 16 |
| RESIDENCIAL PARQUE DOURADINHO | nao_localizado | 8 |
| RESIDENCIAL PARQUE DOURADINHO | numero_exato | 262 |
| RESIDENCIAL QUEBEC | nao_localizado | 1 |
| RESIDENCIAL SAMAMBAIA | cep | 30 |
| RESIDENCIAL SAMAMBAIA | logradouro_cep | 16 |
| RESIDENCIAL SAMAMBAIA | numero_exato | 120 |
| RESIDENCIAL VILLAGE SAO CARLOS II | numero_exato | 2 |
| RIBEIRAO BONITO | logradouro_cep | 1 |
| RIBEIRAO DA ONCA | cep | 1 |
| ROD WASHINGTON LUIZ KM 123 | cep | 1 |
| RODOVIA | cep | 1 |
| RODOVIA SP 318 | cep | 1 |
| ROMEU SANTINI | cep | 38 |
| ROMEU SANTINI | logradouro_cep | 24 |
| ROMEU SANTINI | numero_exato | 62 |
| ROMEU TORTORELLI | cep | 2 |
| ROMEU TORTORELLI | numero_exato | 2 |
| RU | cep | 1 |
| RUAL | cep | 2 |
| RUIRAL | cep | 1 |
| RURAL | cep | 889 |
| RURAL | logradouro_cep | 34 |
| RURAL | nao_localizado | 48 |
| RURAL  VARJAO | cep | 1 |
| RURAL BABILONIA | cep | 1 |
| RURAL- | cep | 1 |
| RURLA | cep | 1 |
| Recreio Campestre | cep | 1 |
| S CARLOS RURAL | cep | 1 |
| S CARLOS RURAL | logradouro_cep | 1 |
| S/DENOMINACAO | cep | 1 |
| SAMAMBAIA RESID. | cep | 1 |
| SAMAMBAIA RESIDENCIAL | logradouro_cep | 1 |
| SANTA ANGELINA | numero_exato | 2 |
| SANTA EUDOXIA | cep | 87 |
| SANTA EUDOXIA | logradouro_cep | 15 |
| SANTA EUDOXIA | nao_localizado | 5 |
| SANTA EUDOXIA | numero_exato | 6 |
| SANTA FELCIA | numero_exato | 1 |
| SANTA FELICIA | cep | 12 |
| SANTA FELICIA | logradouro_cep | 11 |
| SANTA FELICIA | numero_exato | 16 |
| SANTA FELICIA MORADA DOS DEUS | numero_exato | 1 |
| SANTA FELICIDADE | cep | 1 |
| SANTA MARIA | cep | 1 |
| SANTA MARIA II | logradouro_cep | 1 |
| SANTA MARIA II | numero_exato | 1 |
| SANTA MONICA | cep | 2 |
| SANTA MONICA | numero_exato | 2 |
| SANTA PAULA | cep | 3 |
| SANTA PAULA | logradouro_cep | 1 |
| SANTA PAULA | numero_exato | 4 |
| SAO CARLOS | cep | 6 |
| SAO CARLOS | logradouro_cep | 1 |
| SAO CARLOS  V | numero_exato | 1 |
| SAO CARLOS 1 | numero_exato | 1 |
| SAO CARLOS 3 | cep | 2 |
| SAO CARLOS 8 | numero_exato | 1 |
| SAO CARLOS I | logradouro_cep | 1 |
| SAO CARLOS I | numero_exato | 1 |
| SAO CARLOS II | logradouro_cep | 1 |
| SAO CARLOS III | cep | 2 |
| SAO CARLOS III | numero_exato | 3 |
| SAO CARLOS RURAL | cep | 2 |
| SAO CARLOS SCIENCE PARK | cep | 1 |
| SAO CARLOS V | cep | 2 |
| SAO CARLOS V | numero_exato | 2 |
| SAO CARLOS VI | cep | 3 |
| SAO CARLOS VIII | numero_exato | 1 |
| SAO FRANCISCO | cep | 1 |
| SAO JOAO BATISTA | cep | 1 |
| SAO JOAO BATISTA | numero_exato | 2 |
| SAO JOSE | numero_exato | 1 |
| SAO JUDAS TADEU | numero_exato | 1 |
| SEDE | cep | 9 |
| SEDE | logradouro_cep | 1 |
| SESMARIA DO LARANJAL | cep | 2 |
| SITIO BELA VISTA | cep | 1 |
| SITIO CHACRINHA | cep | 1 |
| SITIO DO MELO | logradouro_cep | 1 |
| SITIO ELDORADO | logradouro_cep | 1 |
| SITIO ENCANTADO | cep | 1 |
| SITIO ESTRADA VIVINAL DA BABILONIA, K-3 | cep | 1 |
| SITIO GUARA | cep | 2 |
| SITIO MELO | logradouro_cep | 1 |
| SITIO PRIMAVERA | cep | 1 |
| SITIO SABARA | cep | 1 |
| SITIO SALTINHO | cep | 1 |
| SITIO SANTA ISABEL | cep | 1 |
| SITIO VISTA ALEGRE | cep | 1 |
| SPAZIO MONT ROYAL | logradouro_cep | 3 |
| SPAZIO MONT ROYAL? | logradouro_cep | 1 |
| ST BREJO SECO | nao_localizado | 1 |
| STA FELICIA | cep | 2 |
| STA FELICIA | numero_exato | 1 |
| STA PAULA | cep | 1 |
| STA. MONICA | cep | 1 |
| SWISS PARK RESIDENCIAL | cep | 6 |
| SWISS PARK RESIDENCIAL | logradouro_cep | 3 |
| Santa Eudoxia | cep | 1 |
| TABA YACY | cep | 1 |
| TANGARA | cep | 1 |
| TAQUARAL | cep | 4 |
| TERRA NOVA SAO CARLOS I | numero_exato | 5 |
| TIBAIA DE SAO FERNANDO | cep | 4 |
| TIBAIA DE SAO FERNANDO | nao_localizado | 2 |
| TIBAIA DE SAO FERNANDO II | nao_localizado | 5 |
| TIJUCO PRETO | cep | 17 |
| TIJUCO PRETO | logradouro_cep | 10 |
| TIJUCO PRETO | numero_exato | 43 |
| TREVO MARACANA | logradouro_cep | 1 |
| TUTOIA DO VALE | cep | 1 |
| TUTOIA DO VALLE | cep | 1 |
| TUTOYA DO VALE | cep | 1 |
| TUTOYA DO VALE (VARJAO) | cep | 1 |
| Tutoia do Vale | cep | 1 |
| UFSCAR | cep | 1 |
| UIRAPURU | logradouro_cep | 1 |
| USINA ACUCAREIRA DA SERRA | cep | 1 |
| V BOA VISTA | cep | 1 |
| V LUTFALLA II | numero_exato | 1 |
| V MARCELINO | numero_exato | 1 |
| V MONTEIRO | cep | 1 |
| V N ESTANCIA SUISSA | numero_exato | 1 |
| V PRADO | cep | 3 |
| V PUREZA | cep | 1 |
| V RANCHO VELHO | numero_exato | 1 |
| V STA MADRE CABRINI | numero_exato | 1 |
| VALE DA SANTA FELICIDADE | cep | 2 |
| VALE DA STA FELICIDADE | cep | 1 |
| VALE SANTA FELICIDADADE | cep | 1 |
| VALE SANTA FELICIDADE | cep | 24 |
| VALE SANTA FELICIDADE | logradouro_cep | 7 |
| VALE SANTA FELICIDADE | numero_exato | 9 |
| VALE STA FELICIDADE | cep | 2 |
| VALPARAISO 2 | cep | 1 |
| VARJAO | cep | 8 |
| VARJO | cep | 1 |
| VILA | numero_exato | 1 |
| VILA  BELA  VISTA | cep | 1 |
| VILA  CELINA | cep | 1 |
| VILA  IZABEL | cep | 1 |
| VILA  IZABEL | logradouro_cep | 1 |
| VILA  LUTFALA  I | numero_exato | 1 |
| VILA  PRADO | logradouro_cep | 1 |
| VILA  PRADO | numero_exato | 1 |
| VILA ALPES | cep | 27 |
| VILA ALPES | logradouro_cep | 21 |
| VILA ALPES | numero_exato | 44 |
| VILA ARNALDO | cep | 1 |
| VILA ARNALDO | logradouro_cep | 8 |
| VILA ARNALDO | numero_exato | 17 |
| VILA BELA VISTA | cep | 10 |
| VILA BELA VISTA | logradouro_cep | 4 |
| VILA BELA VISTA | numero_exato | 13 |
| VILA BOA VISTA | cep | 88 |
| VILA BOA VISTA | logradouro_cep | 34 |
| VILA BOA VISTA | numero_exato | 309 |
| VILA BOA VISTA 1 | cep | 256 |
| VILA BOA VISTA 1 | logradouro_cep | 34 |
| VILA BOA VISTA 1 | numero_exato | 172 |
| VILA BOA VISTA 2 | cep | 3 |
| VILA BOA VISTA 2 | numero_exato | 1 |
| VILA BOA VISTA 2? | numero_exato | 1 |
| VILA BOA VISTA I | cep | 1 |
| VILA BOA VISTA I | numero_exato | 3 |
| VILA BOA VISTA II | numero_exato | 2 |
| VILA BRASILIA | cep | 161 |
| VILA BRASILIA | logradouro_cep | 35 |
| VILA BRASILIA | numero_exato | 273 |
| VILA CARMEM | cep | 24 |
| VILA CARMEM | logradouro_cep | 23 |
| VILA CARMEM | numero_exato | 139 |
| VILA CARMEN | cep | 4 |
| VILA CARMEN | numero_exato | 1 |
| VILA CELINA | cep | 6 |
| VILA CELINA | logradouro_cep | 19 |
| VILA CELINA | nao_localizado | 1 |
| VILA CELINA | numero_exato | 101 |
| VILA CONCEICAO | cep | 1 |
| VILA CONCEICAO | logradouro_cep | 10 |
| VILA CONCEICAO | nao_localizado | 1 |
| VILA CONCEICAO | numero_exato | 56 |
| VILA CONCEIO | logradouro_cep | 1 |
| VILA COSTA DO SOL | cep | 87 |
| VILA COSTA DO SOL | logradouro_cep | 85 |
| VILA COSTA DO SOL | nao_localizado | 2 |
| VILA COSTA DO SOL | numero_exato | 392 |
| VILA COSTA SOL | numero_exato | 1 |
| VILA DERIGGE | cep | 3 |
| VILA DERIGGE | numero_exato | 1 |
| VILA DERIGGI | cep | 12 |
| VILA DERIGGI | logradouro_cep | 3 |
| VILA DERIGGI | numero_exato | 39 |
| VILA ELISABETH | numero_exato | 2 |
| VILA ELIZABETH | cep | 9 |
| VILA ELIZABETH | logradouro_cep | 3 |
| VILA ELIZABETH | numero_exato | 24 |
| VILA FARIA | cep | 26 |
| VILA FARIA | logradouro_cep | 91 |
| VILA FARIA | numero_exato | 167 |
| VILA INDUSTRIAL | cep | 1 |
| VILA INDUSTRIAL | logradouro_cep | 2 |
| VILA IRENE | cep | 5 |
| VILA IRENE | logradouro_cep | 3 |
| VILA IRENE | numero_exato | 30 |
| VILA ISABEL | cep | 6 |
| VILA ISABEL | logradouro_cep | 1 |
| VILA ISABEL | numero_exato | 7 |
| VILA IZABEL | cep | 36 |
| VILA IZABEL | logradouro_cep | 47 |
| VILA IZABEL | nao_localizado | 1 |
| VILA IZABEL | numero_exato | 220 |
| VILA JACOBUCCI | cep | 4 |
| VILA JACOBUCCI | logradouro_cep | 18 |
| VILA JACOBUCCI | numero_exato | 106 |
| VILA JACOBUCI | numero_exato | 2 |
| VILA LAURA | cep | 1 |
| VILA LAURA | logradouro_cep | 2 |
| VILA LUFTALLA | numero_exato | 1 |
| VILA LUTFALA | logradouro_cep | 1 |
| VILA LUTFALA | numero_exato | 1 |
| VILA LUTFALA II | numero_exato | 1 |
| VILA LUTFALLA | cep | 3 |
| VILA LUTFALLA | logradouro_cep | 58 |
| VILA LUTFALLA | nao_localizado | 2 |
| VILA LUTFALLA | numero_exato | 175 |
| VILA LUTFALLA  I | numero_exato | 1 |
| VILA LUTFALLA I | numero_exato | 2 |
| VILA LUTFALLA II | numero_exato | 2 |
| VILA MARCELINO | cep | 10 |
| VILA MARCELINO | logradouro_cep | 18 |
| VILA MARCELINO | numero_exato | 321 |
| VILA MARIGO | cep | 1 |
| VILA MARIGO | logradouro_cep | 1 |
| VILA MARIGO | numero_exato | 3 |
| VILA MARINA | cep | 16 |
| VILA MARINA | logradouro_cep | 57 |
| VILA MARINA | numero_exato | 62 |
| VILA MAX | logradouro_cep | 2 |
| VILA MAX | numero_exato | 3 |
| VILA MONTE CARLO | cep | 22 |
| VILA MONTE CARLO | logradouro_cep | 9 |
| VILA MONTE CARLO | numero_exato | 56 |
| VILA MONTEIRO | cep | 12 |
| VILA MONTEIRO | logradouro_cep | 19 |
| VILA MONTEIRO | numero_exato | 98 |
| VILA MONTEIRO ( GLEBA 1) | numero_exato | 1 |
| VILA MONTEIRO ( GLEBA I) | numero_exato | 1 |
| VILA MONTEIRO (GLEBA 1) | logradouro_cep | 2 |
| VILA MONTEIRO (GLEBA 1) | numero_exato | 11 |
| VILA MONTEIRO (GLEBA I) | cep | 75 |
| VILA MONTEIRO (GLEBA I) | logradouro_cep | 108 |
| VILA MONTEIRO (GLEBA I) | numero_exato | 603 |
| VILA MONTEIRO (GLEBA1) | logradouro_cep | 2 |
| VILA MONTEIRO (GLEBA1) | numero_exato | 2 |
| VILA MONTEIRO - GLEBA 1 | numero_exato | 1 |
| VILA MONTEIRO GLEBA 1 | numero_exato | 2 |
| VILA MONTEIRO GLEBA I | logradouro_cep | 5 |
| VILA MONTEIRO GLEBA I | numero_exato | 11 |
| VILA MORUMBI | cep | 3 |
| VILA MORUMBI | logradouro_cep | 26 |
| VILA MORUMBI | numero_exato | 177 |
| VILA N.E.SUISSA | numero_exato | 1 |
| VILA NERI | logradouro_cep | 2 |
| VILA NERY | cep | 20 |
| VILA NERY | logradouro_cep | 18 |
| VILA NERY | numero_exato | 44 |
| VILA NOSSA SENHORA DE FATIMA | cep | 6 |
| VILA NOSSA SENHORA DE FATIMA | logradouro_cep | 6 |
| VILA NOSSA SENHORA DE FATIMA | numero_exato | 59 |
| VILA PARDO | cep | 1 |
| VILA PELICANO | cep | 2 |
| VILA PELICANO | logradouro_cep | 4 |
| VILA PELICANO | numero_exato | 41 |
| VILA PRADO | cep | 453 |
| VILA PRADO | logradouro_cep | 235 |
| VILA PRADO | nao_localizado | 2 |
| VILA PRADO | numero_exato | 951 |
| VILA PUREZA | cep | 16 |
| VILA PUREZA | logradouro_cep | 5 |
| VILA PUREZA | nao_localizado | 2 |
| VILA PUREZA | numero_exato | 29 |
| VILA RANCHO VELHO | logradouro_cep | 6 |
| VILA RANCHO VELHO | numero_exato | 106 |
| VILA REAL | cep | 1 |
| VILA REAL | numero_exato | 1 |
| VILA REDENCAO | cep | 1 |
| VILA RICETTI | numero_exato | 1 |
| VILA SANTA HELENA | cep | 1 |
| VILA SANTA MADRE CABRINE | numero_exato | 2 |
| VILA SANTA MADRE CABRINI | cep | 33 |
| VILA SANTA MADRE CABRINI | logradouro_cep | 6 |
| VILA SANTA MADRE CABRINI | numero_exato | 69 |
| VILA SANTA MARIA | logradouro_cep | 1 |
| VILA SANTA MARIA | numero_exato | 1 |
| VILA SANTA MARIA II | numero_exato | 1 |
| VILA SANTA MARINA | cep | 1 |
| VILA SANTO ANTONIO | logradouro_cep | 3 |
| VILA SANTO ANTONIO | numero_exato | 9 |
| VILA SAO CAETANO | cep | 4 |
| VILA SAO CAETANO | logradouro_cep | 1 |
| VILA SAO CAETANO | numero_exato | 1 |
| VILA SAO GABRIEL | cep | 2 |
| VILA SAO GABRIEL | numero_exato | 1 |
| VILA SAO JOAO | logradouro_cep | 1 |
| VILA SAO JOAO BATISTA | logradouro_cep | 1 |
| VILA SAO JOSE | cep | 64 |
| VILA SAO JOSE | logradouro_cep | 18 |
| VILA SAO JOSE | nao_localizado | 2 |
| VILA SAO JOSE | numero_exato | 109 |
| VILA SO JOSE | cep | 1 |
| VILA SONIA | cep | 7 |
| VILA SONIA | logradouro_cep | 12 |
| VILA SONIA | nao_localizado | 1 |
| VILA SONIA | numero_exato | 15 |
| VILA STO ANTONIO | cep | 2 |
| VILA VISTA ALEGRE | cep | 16 |
| VILA VISTA ALEGRE | logradouro_cep | 55 |
| VILA VISTA ALEGRE | numero_exato | 15 |
| VILAS MONTEIRO(GLEBA01) | numero_exato | 1 |
| VILLAGE DAMHA III | numero_exato | 1 |
| VINTE E NOVE | cep | 2 |
| VKILA MARCELINO | numero_exato | 1 |
| VL  INDUSTRIAL ARONA | cep | 1 |
| VL B VISTA | cep | 1 |
| VL BELA VISTA | cep | 4 |
| VL BELA VISTA | logradouro_cep | 1 |
| VL BELA VISTA | numero_exato | 3 |
| VL BOA VISTA | cep | 11 |
| VL BOA VISTA | numero_exato | 2 |
| VL BOA VISTA  I | cep | 1 |
| VL BOA VISTA 1 | numero_exato | 1 |
| VL BRASILIA | cep | 1 |
| VL BRASILIA | numero_exato | 2 |
| VL CONCEICAO | numero_exato | 1 |
| VL COSTA DO SOL | cep | 2 |
| VL COSTA DO SOL | numero_exato | 2 |
| VL COSTA DO SUL | numero_exato | 1 |
| VL DERIGGI | cep | 1 |
| VL DERIGGI | numero_exato | 2 |
| VL ELIZABETH | numero_exato | 2 |
| VL FARIA | cep | 1 |
| VL FARIA | logradouro_cep | 4 |
| VL FARIA | numero_exato | 2 |
| VL IRENE | cep | 1 |
| VL ISABEL | logradouro_cep | 2 |
| VL IZABEL | cep | 4 |
| VL IZABEL | numero_exato | 2 |
| VL LAURA | numero_exato | 1 |
| VL LUTFALLA | numero_exato | 2 |
| VL LUTFALLA I | numero_exato | 3 |
| VL LUTFFALA | numero_exato | 1 |
| VL MARCELINO | cep | 1 |
| VL MARCELINO | numero_exato | 5 |
| VL MARILIA | cep | 1 |
| VL MARINA | cep | 5 |
| VL MARINA | logradouro_cep | 1 |
| VL MARINA | numero_exato | 1 |
| VL MONTEIRO | cep | 2 |
| VL MONTEIRO | logradouro_cep | 1 |
| VL MONTEIRO | numero_exato | 6 |
| VL MONTEIRO (GLEBA 1) | numero_exato | 1 |
| VL MORUMBI | numero_exato | 1 |
| VL NERI | cep | 1 |
| VL NERI | logradouro_cep | 2 |
| VL NERI | numero_exato | 1 |
| VL NERY | cep | 6 |
| VL NERY | logradouro_cep | 4 |
| VL NERY | numero_exato | 8 |
| VL NOVA ESTANCIA SUISSA | logradouro_cep | 1 |
| VL NOVA SAO CARLOS | cep | 1 |
| VL PELICANO | logradouro_cep | 1 |
| VL PQUE INDUSTRIAL | logradouro_cep | 1 |
| VL PRADO | cep | 13 |
| VL PRADO | logradouro_cep | 2 |
| VL PRADO | numero_exato | 9 |
| VL PUREZA | logradouro_cep | 1 |
| VL PUREZA | numero_exato | 3 |
| VL S J BATISTA | numero_exato | 1 |
| VL S JOAO BATISTA | numero_exato | 2 |
| VL S MADRE CABRINI | numero_exato | 1 |
| VL SANTO ANTONIO | cep | 1 |
| VL SANTO ANTONIO | numero_exato | 4 |
| VL SAO CAETANO | cep | 1 |
| VL SAO JOSE | cep | 3 |
| VL SAO JOSE | logradouro_cep | 1 |
| VL SAO JOSE | numero_exato | 3 |
| VL STA M CABRINE | logradouro_cep | 1 |
| VL STO ANTONIO | logradouro_cep | 1 |
| VL VISTA ALEGRE | cep | 2 |
| VL. BELA VISTA | numero_exato | 1 |
| VL. BOA VISTA | numero_exato | 1 |
| VL. BRASILIA | numero_exato | 1 |
| VL. CARMEM | cep | 1 |
| VL. CELINA | cep | 1 |
| VL. FARIA | numero_exato | 1 |
| VL. HELENA | numero_exato | 1 |
| VL. IZABEL | cep | 1 |
| VL. LUTFALLA | logradouro_cep | 1 |
| VL. MONTEIRO | numero_exato | 1 |
| VL. N.SRA. DE FATIMA | logradouro_cep | 1 |
| VL. NOVA EST. SUICA | numero_exato | 1 |
| VL. PRADO | cep | 1 |
| VL. PRADO | numero_exato | 1 |
| VL. PUREZA | cep | 1 |
| VL. PUREZA | numero_exato | 1 |
| VL. SAO JOSE | logradouro_cep | 1 |
| VL.BOA VISTA | cep | 2 |
| VL.BRASILIA | cep | 1 |
| VL.CARMEN | cep | 1 |
| VL.ISABEL | cep | 2 |
| VL.IZABEL | numero_exato | 2 |
| VL.JACOBUCCI | numero_exato | 2 |
| VL.MARCELINO | cep | 1 |
| VL.MONTEIRO | logradouro_cep | 1 |
| VL.MONTEIRO | numero_exato | 2 |
| VL.NERY | logradouro_cep | 3 |
| VL.NERY | numero_exato | 1 |
| VL.PRADO | numero_exato | 1 |
| VL.S.J.BATISTA | numero_exato | 1 |
| VLA FARIA | cep | 1 |
| VLA PUREZA | cep | 1 |
| ZINA RURAL | cep | 1 |
| ZONA  RURAL | logradouro_cep | 1 |
| ZONA RUAL | cep | 8 |
| ZONA RUAL | logradouro_cep | 1 |
| ZONA RURAC | cep | 1 |
| ZONA RURAL | cep | 415 |
| ZONA RURAL | logradouro_cep | 23 |
| ZONA RURAL | nao_localizado | 18 |
| ZONA RURAL - SITIO PATROPI | cep | 1 |
| ZONRA RURAL | cep | 1 |
| ZONS RURAL | cep | 1 |
| agua vermelha | logradouro_cep | 1 |
