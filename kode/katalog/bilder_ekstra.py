"""Ekstra bilder per reisemål (etter hovedbildet), valgt for hånd etter visuell kontroll 2026-12-21.

Kandidater kom fra bildene i engelske Wikipedia-artikler om høydepunktene og fra søk på
Wikimedia Commons, filtrert på fri lisens, liggende format og størrelse (bilder._vurder).
Hvert bilde er sett på i 330 px; kart, logoer, malerier, interiør uten stedspreg og
nesten-duplikater av hovedbildet er forkastet. Alt-teksten beskriver det som faktisk vises.
Bilder merket «automatisk» er valgt uten visuell kontroll (etter beskjed fra brukeren),
bare ut fra filnavn og metadata; alt-teksten er skrevet fra filtittel og Commons-beskrivelse.
"""

EKSTRA: dict[str, list[tuple[str, str]]] = {
    'stockholm': [
        ('File:The Warship Vasa - Bow side.JPG', 'Orlogsskipet Vasa fra 1628 i Vasamuseet'),
        ('File:Korsö Kroksö Sandön February 2013.jpg', 'Øyer i Stockholms skjærgård sett fra lufta'),
        ('File:Vaxholm fortress.jpg', 'Vaxholm festning på en holme i skjærgården'),
    ],
    'kobenhavn': [
        ('File:Tivoli Gardens 4.jpg', 'Hovedinngangen til Tivoli sett ovenfra'),
        ('File:Islands Brygge CPH.jpg', 'Havnefronten ved Islands Brygge i kveldslys'),
        ('File:2018 - Christiansborg from the Marble Bridge.jpg', 'Christiansborg slott sett fra Marmorbroen i blåtimen'),
    ],
    'reykjavik': [
        ('File:Exterior of Hallgrímskirkja in Reykjavík, Iceland April 2016 03.jpg', 'Hallgrímskirkja i Reykjavík'),
        ('File:BlueLagoon Noface.jpg', 'Badende i det melkeblå vannet i Blå lagune'),
        ('File:Vik Cliffs.jpg', 'Svart sandstrand og klippesøylene Reynisdrangar ved Vík'),
    ],
    'lofoten': [
        ('File:Henningsvær marina buildings.jpg', 'Hus og brygger speiler seg i havna i Henningsvær'),
        ('File:Nusfjord.jpg', 'Røde rorbuer på påler i Nusfjord'),
        ('File:Hamnøya, Toppøya, Olenilsøya and other islands of Reinefjorden in Moskenes, Nordland, Norway, 2022 June.jpg', 'Rorbuene på Hamnøy med fjellene bak i kveldssol'),
    ],
    'are': [
        ('File:Åre kabinbana.JPG', 'Kabinbanen opp Åreskutan over snødekte bakker'),
        ('File:Tännforsen.jpg', 'Fossen Tännforsen med regnbue i sprøytet'),
        ('File:Åre gondolen.JPG', 'Gondolheis over en preparert bakke i Åre'),
    ],
    'london': [
        ('File:London 2018 March IMG 0663.jpg', 'Folk og matboder under glasstaket i Borough Market'),
        ('File:Tate Modern - Bankside Power Station.jpg', 'Tate Modern i det gamle kraftverket ved Themsen'),
        ('File:Palace of Westminster as seen from Westminster Bridge.jpg', 'Parlamentet og Big Ben sett fra Westminster Bridge'),
    ],
    'edinburgh': [
        ('File:Edinburgh Castle Rock.jpg', 'Edinburgh Castle på borgklippen over byen'),
        ('File:High Street, Edinburgh.JPG', 'High Street på Royal Mile med kirketårnet til Tron Kirk'),
        ('File:Dean Village, Edinburgh (37952869852).jpg', 'Elva Water of Leith gjennom Dean Village'),
    ],
    'dublin': [
        ('File:The entrance of the historic Trinity College (Unsplash).jpg', 'Inngangen til Trinity College fra College Green'),
        ('File:Howth - aerial - 2025-08-02 12.jpg', "Havna i Howth og øya Ireland's Eye sett fra lufta"),
        ("File:St. Kevin's Kitchen, Glendalough, Co. Wicklow (2023).jpg", "Steinkirken St. Kevin's Kitchen og rundtårnet i Glendalough"),
    ],
    'paris': [
        ('File:View from Notre-Dame de Paris, 24 June 2014 004.jpg', 'Takene i Paris mot Montmartre og Sacré-Cœur'),
        ('File:Crowd in the Jardin des Tuileries, Paris July 2014.jpg', 'Folk i parkgangen i Tuileriene'),
        ('File:Sous la Tour Eiffel 1.jpg', 'Jernkonstruksjonen i Eiffeltårnet sett nedenfra'),
    ],
    'amsterdam': [
        ('File:Eerste Leliedwarsstraat.jpg', 'Smal gate i Jordaan med tårnet på Westerkerk'),
        ('File:Zaanstad Zaanse Schans 22.jpg', 'Vindmøller og grønne hus i Zaanse Schans'),
        ('File:Amsterdam, Vondelpark, at the pond-2.jpg', 'Dam med trær og plen i Vondelpark'),
    ],
    'nice': [
        ('File:Promenade des Anglais in Nice.jpg', 'Folk på Promenade des Anglais langs stranda i Nice'),
        ('File:Èze Alpes Maritimes France (261171069).jpeg', 'Landsbyen Èze på en klippetopp over havet'),
        ('File:Port Hercules, Monaco.jpg', 'Båthavnen Port Hercule i Monaco'),
    ],
    'provence': [
        ('File:Lavender fileds in Valensole.jpg', 'Lavendelåker i solnedgang på Valensole-platået'),
        ('File:Pont du Gard HDR 2.jpg', 'Romerske Pont du Gard over elva Gardon'),
        ('File:En-Vau calanque 4.jpg', "Turkist vann i Calanque d'En-Vau mellom kalksteinsklipper"),
    ],
    'chamonix': [
        ('File:Chamonix valley from la Flégère,2010 07.JPG', 'Chamonix-dalen og Mont Blanc-massivet sett fra La Flégère'),
        ('File:Mont Blanc été 2026.jpg', 'Mont Blanc i kveldslys'),
        ('File:Mer de Glace 4.JPG', 'Isbreen Mer de Glace mellom tindene'),
    ],
    'val-thorens': [
        ('File:Station et chapelle de Val Thorens vues du télésiège (hiver 2019).JPG', 'Val Thorens og kapellet sett fra stolheisen om vinteren'),
        ('File:Station de Val Thorens en hiver (février 2024) 1.JPG', 'Skistasjonen Val Thorens i februar'),
        ('File:Val Thorens @ Lac de la Portette 01.jpg', 'Lac de la Portette ved Val Thorens'),
    ],
    'berlin': [
        ('File:Berlin Museumsinsel Fernsehturm.jpg', 'Bode-museet på Museumsinsel med TV-tårnet bak'),
        ('File:Segment with Graffiti of the Berlin Wall (3 of 4) (cropped).jpg', 'Veggmaleri med «broderkysset» på East Side Gallery'),
        ('File:Schloss Sanssouci 2014.jpg', 'Slottet Sanssouci i Potsdam over vinterrassene'),
    ],
    'wien': [
        ('File:Palacio Belvedere, Viena, Austria, 2020-02-01, DD 93-95 HDR.jpg', 'Øvre Belvedere speiler seg i dammen i skumringen'),
        ('File:Wien - Neue Hofburg.JPG', 'Neue Hofburg og rytterstatuen på Heldenplatz'),
        ('File:Otto Wagner Pavillon - Karlsplatz.jpg', 'Otto Wagners jugendpaviljong på Karlsplatz'),
    ],
    'interlaken': [
        ('File:Grindelwald View 02.jpg', 'Grindelwald med Eiger bak'),
        ('File:1 Mürren 2022.jpg', 'Landsbyen Mürren på fjellhylla over Lauterbrunnen-dalen'),
        ('File:Sphinx et Jungfrau - img 06980.jpg', 'Sphinx-observatoriet på Jungfraujoch med Jungfrau'),
    ],
    'zermatt': [
        ('File:Panorama vom Gornergrat-Zermatt.jpg', 'Panoramautsikt fra Gornergrat over fjellene ved Zermatt'),
        ('File:1 zermatt night 2012.jpg', 'Zermatt i kveldsmørket med Matterhorn bak'),
        ('File:Pfarrkirche St Mauritius Zermatt 20110605.jpg', 'Kirken St. Mauritius midt i Zermatt'),
    ],
    'st-anton': [
        ('File:Lech am Arlberg 2006.jpg', 'Snødekte Lech am Arlberg mellom fjellene'),
        ('File:Sonnenkopf Ski Arlberg (203037195).jpeg', 'Brede pister i Ski Arlberg-området'),
        ('File:Valluga aus Almajurtal.jpg', 'Valluga sett fra Almajurtal'),
    ],
    'praha': [
        ('File:Prague from Powder Tower 01.jpg', 'Týnkirken og gamlebyen i skumring, sett fra Kruttårnet'),
        ('File:Parník Vyšehrad pod Vyšehradem.jpg', 'Vyšehrad på klippen over Vltava med en elvebåt'),
        ('File:Prague - New Royal Palace gate.jpg', 'Vakter ved porten til Praha slott'),
    ],
    'krakow': [
        ('File:Wawel (4).jpg', 'Wawel-slottet og katedralen ved Wisła sett fra lufta'),
        ('File:Old Synagogue, 24 Szeroka Street, Kazimierz, Kraków, Poland.jpg', 'Den gamle synagogen i Szeroka-gata i Kazimierz'),
        ('File:Αλατωρυχεία Βιελίτσκα 5021.jpg', 'Det underjordiske kapellet i saltgruva i Wieliczka'),
    ],
    'budapest': [
        ('File:Budapest Széchenyi Baths R02.jpg', 'Széchenyi-badet i Bypark'),
        ("File:Fisherman's Bastion, Hungary - Budapest (28388298082).jpg", 'Trapper og tårn på Fiskerbastionen'),
        ('File:Széchenyi Chain Bridge in Budapest at night.jpg', 'Kjedebroen over Donau i kveldsbelysning'),
    ],
    'tallinn': [
        ('File:Toompea loss 2014.jpg', 'Toompea slott med Lange Hermann-tårnet i snø'),
        ('File:Kadriorg.JPG', 'Allé med høstløv i Kadriorg-parken'),
        ('File:Hommik Viru rabas.jpg', 'Plankesti gjennom furuskog i morgendis i Lahemaa'),
    ],
    'lisboa': [
        ('File:Lisbon Torre de Belém BW 2018-10-03 16-34-03.jpg', 'Belém-tårnet ved Tejo'),
        ('File:Views of the cloisters of Mosteiro dos Jerónimos 8498.jpg', 'Klostergangen i Jerónimos-klosteret'),
        ('File:Sintra - Palacio da Pena (20332995770).jpg', 'Det fargerike Pena-palasset i skogen over Sintra'),
    ],
    'porto': [
        ('File:DouroVallei105923 2012.jpg', 'Vinterrasser i Douro-dalen'),
        ('File:Rabelos en el río Duero, Vila Nova de Gaia, Portugal, 2012-05-09, DD 14.JPG', 'Rabelo-båter på Douro foran Ribeira'),
        ('File:Ayuntamiento de Oporto, Portugal, 2012-05-09, DD 03.JPG', 'Rådhuset i enden av Avenida dos Aliados'),
    ],
    'algarve': [
        ('File:Praia de Marinha.jpg', 'Sandstrand og turkist vann ved Praia da Marinha'),
        ('File:Lagos fortress pic 01.jpg', 'Byporten i festningsmuren i Lagos med palmer'),
        ('File:Vista Tavira.jpg', 'Hvite hus og kirkekupler i Tavira'),
    ],
    'barcelona': [
        ('File:Sagrada Família, Columns.jpg', 'Søylene og hvelvet inne i Sagrada Família'),
        ('File:Aerial view of Barceloneta Beach and Port Vell in Barcelona, Spain (51226238126).jpg', 'Stranda i Barceloneta og byen sett fra lufta'),
        ('File:Font Màgica del Montjuïc.jpg', 'Den opplyste fontenen Font Màgica på Montjuïc'),
    ],
    'sevilla': [
        ('File:Real Alcázar de Sevilla, Sevilla (42052074324).jpg', 'Gårdsplassen foran kongepalasset i Real Alcázar'),
        ('File:Metropolparasolnov2011001.jpg', 'Treverket Metropol Parasol opplyst om kvelden'),
        ('File:Giralda view to Real Alcazar.jpg', 'Takene i Sevilla sett fra Giralda-tårnet'),
    ],
    'malaga': [
        ('File:Da Gibralfaro (cropped)2.jpg', 'Utsikt fra Gibralfaro over havna og Málaga'),
        ('File:Caminito del Rey 4.jpg', 'Turgåere på gangbroen Caminito del Rey i fjellveggen'),
        ('File:Panorama of Ronda.jpg', 'Ronda og broen Puente Nuevo over kløfta'),
    ],
    'mallorca': [
        ('File:Kathedrale von Palma II.jpg', 'Katedralen La Seu i Palma'),
        ('File:Deia (part of) majorca spain arp.jpg', 'Steinhus i landsbyen Deià i Tramuntana-fjellene'),
        ('File:Serra de Tramuntana (2016.05.17).jpg', 'Den svingete veien ned mot Sa Calobra i Serra de Tramuntana'),
    ],
    'gran-canaria': [
        ('File:Roque Nublo 2024-12-14.jpg', 'Klippetårnet Roque Nublo'),
        ('File:Puerto de Mogán, May 2018 -02.jpg', 'Stranda og småbåthavna i Puerto de Mogán'),
        ('File:Gran Canaria, Caldera de Tejeda.jpg', 'Fjellrygger i morgendis rundt Caldera de Tejeda'),
    ],
    'tenerife': [
        ('File:Masca08.jpg', 'Blomster og et hvitt hus i landsbyen Masca under fjellveggene'),
        ('File:Los Gigantes, Tenerife, España, 2012-12-16, DD 05.jpg', 'Klippene Los Gigantes som stuper i havet'),
        ('File:La Laguna BW 5.JPG', 'Trær og fontene på et torg i La Laguna'),
    ],
    'madeira': [
        ('File:Funchal, Jardins da Quinta Vigia (lookout).jpg', 'Funchal og havna sett fra Quinta Vigia med blomster i forgrunnen'),
        ('File:Porto Moniz from the south 2013.JPG', 'Porto Moniz på nordvestkysten av Madeira, sett ovenfra'),
        ('File:Ponta de São Lourenço north north east.jpg', 'Klippene på halvøya Ponta de São Lourenço'),
    ],
    'azorene': [
        ('File:Lagoa do Fogo, Miradouro da Serra da Barrosa, Vila Franca do Campo, ilha de São Miguel, Açores.JPG', 'Kratersjøen Lagoa do Fogo under skyer'),
        ('File:Vale das Furnas, Povoação, ilha de São Miguel, Açores.JPG', 'Hus og grønne åser i Furnas-dalen'),
        ('File:Portas da Cidade, Ponta Delgada, isla de San Miguel, Azores, Portugal, 2020-07-29, DD 123-125 HDR.jpg', 'Byporten Portas da Cidade i Ponta Delgada om kvelden'),
    ],
    'roma': [
        ('File:Arch Septimius Severus Column Phocas Forum Romanum Rome.jpg', 'Septimius Severus-buen og søyler i Forum Romanum'),
        ('File:Basilica di San Pietro in Vaticano September 2015-1a.jpg', 'Peterskirken sett fra Petersplassen'),
        ('File:Fontana di Trevi di notte.JPG', 'Trevifontenen opplyst om kvelden'),
    ],
    'firenze': [
        ('File:Ponte Vecchio from Ponte alle Grazie.jpg', 'Ponte Vecchio over Arno'),
        ('File:Florence, Italy - panoramio (125).jpg', 'Gården mellom Uffizi-galleriene mot Arno'),
        ('File:Piazza Signoria - Firenze.jpg', 'Palazzo Vecchio på Piazza della Signoria'),
    ],
    'toscana': [
        ('File:Il campo view from torre.jpg', 'Piazza del Campo i Siena sett fra rådhustårnet'),
        ('File:San Gimignano Tramonto.jpg', 'Tårnene i San Gimignano i kveldslys'),
        ('File:1 montepulciano aerial 2024.jpg', 'Montepulciano på åsen sett fra lufta'),
    ],
    'venezia': [
        ('File:Piazza San Marco (Venice) at night-msu-2021-6449-.jpg', 'Markusplassen med kampanilen i blåtimen'),
        ('File:Burano, fondamenta di terranova 02.jpg', 'Fargerike hus og båter langs kanalen på Burano'),
        ("File:Venice Ponte dell'Accademia Grand Canal santa Maria della Salute 2.jpg", 'Canal Grande med kirken Santa Maria della Salute'),
    ],
    'amalfi': [
        ('File:Amalfi sea view Italy.JPG', 'Amalfi under fjellsidene, sett fra sjøen'),
        ('File:Ravello, Villa Rufolo - panoramio.jpg', 'Pinjetre og utsikt over kysten fra Villa Rufolo i Ravello'),
        ('File:Habour of Capri.JPG', 'Båter i havna på Capri med fjellene bak'),
    ],
    'sicilia': [
        ('File:MountEtna Erupting as seen from Taormina.jpg', 'Etna med askesky sett fra Taormina'),
        ("File:Ortigia dall'alto.jpg", 'Ortigia i Syracusa sett fra lufta'),
        ('File:IsolaBella as seen from the beach.jpg', 'Øya Isola Bella og stranda nedenfor Taormina'),
    ],
    'dolomittene': [
        ('File:Saslonch udu da Mont de Seuc.jpg', 'Langkofel-massivet i kveldssol over Seiser Alm'),
        ('File:Drei Zinnen Tre Cime di Lavaredo Dolomites.jpg', 'De tre tindene Tre Cime di Lavaredo over skyene'),
        ('File:Urtijëi cun l Sela Y Saslonch da Tlesura.jpg', 'Ortisei i Val Gardena med fjelltoppene bak'),
    ],
    'cinque-terre': [
        ('File:Vernazza and the sea, Cinque Terre, Italy.jpg', 'Vernazza ved havet i Cinque Terre'),  # automatisk, ikke sett på
        ('File:Riomaggiore sea view.jpg', 'Riomaggiore sett fra sjøen'),  # automatisk, ikke sett på
        ('File:Monterosso al Mare-panorama-paese.jpg', 'Utsikt over Monterosso al Mare'),  # automatisk, ikke sett på
    ],
    'malta': [
        ('File:St Sebastian Curtain (cropped).jpg', 'Festningsmuren St Sebastian Curtain i Valletta'),  # automatisk, ikke sett på
        ('File:Malta - Mdina (Triq San Oswald) 02 ies.jpg', 'Den befestede byen Mdina sett fra Mtarfa'),  # automatisk, ikke sett på
        ("File:Malta - Ghajnsielem - Comino - Quarantine station (St. Mary's Tower) 01 ies.jpg", "Den gamle karantenestasjonen på Comino sett fra St. Mary's Tower"),  # automatisk, ikke sett på
    ],
    'athen': [
        ('File:Attica 06-13 Athens 50 View from Philopappos - Acropolis Hill.jpg', 'Akropolis sett fra Filopappos-høyden'),  # automatisk, ikke sett på
        ('File:Carrer del barri de Plaka, Atenes.JPG', 'Gate i bydelen Plaka i Athen'),  # automatisk, ikke sett på
        ('File:Λυκαβηττός - Mount Lycabettus.jpg', 'Lykabettos-høyden i Athen'),  # automatisk, ikke sett på
    ],
    'kreta': [
        ('File:Walkers in the Samariá Gorge - 2022-07-25.jpg', 'Turgåere i Samaria-kløfta'),  # automatisk, ikke sett på
        ('File:Afbeelding 175.jpg', 'Den venetianske festningen på Gramvousa over havet ved Balos'),  # automatisk, ikke sett på
        ('File:Elafonissos R01.jpg', 'Stranda og øya Elafonisi på Kreta'),  # automatisk, ikke sett på
    ],
    'santorini': [
        ('File:FIRA-SANTORIN.JPG', 'Fira på kraterkanten på Santorini'),  # automatisk, ikke sett på
        ('File:Oia sunset - panoramio (2).jpg', 'Solnedgang over Oia på Santorini'),  # automatisk, ikke sett på
        ('File:Ancient Akrotiri.jpeg', 'Utgravningene i oldtidsbyen Akrotiri'),  # automatisk, ikke sett på
    ],
    'rhodos': [
        ('File:Fortifications of the Medieval City of Rhodes Viewed from the East.jpg', 'Festningsmurene rundt middelalderbyen på Rhodos, sett fra øst'),  # automatisk, ikke sett på
        ('File:Lindos View of the Acropolis and town from the north-east. Rhodes, Greece.jpg', 'Akropolis og landsbyen Lindos sett fra nordøst'),  # automatisk, ikke sett på
        ('File:Colorful houses symi.jpg', 'Fargerike hus på øya Symi'),  # automatisk, ikke sett på
    ],
    'dubrovnik': [
        ('File:Shopping street Stradun in the historical center of Dubrovnik, Croatia (48613019536).jpg', 'Gata Stradun i gamlebyen i Dubrovnik'),  # automatisk, ikke sett på
        ('File:Dubrovnik 2016-05-26 DSC06253 view from the wall twd Lokrum.jpg', 'Utsikt fra bymuren i Dubrovnik mot Lokrum'),  # automatisk, ikke sett på
        ('File:Bokar Fortress, Dubrovnik 01.jpg', 'Festningen Bokar i bymuren i Dubrovnik'),  # automatisk, ikke sett på
    ],
    'split': [
        ('File:Split2006.2.JPG', 'Vestibulen i Diokletians palass i Split'),  # automatisk, ikke sett på
        ('File:The Spanish Fortress in Hvar, Croatia.jpg', 'Den spanske festningen over Hvar'),  # automatisk, ikke sett på
        ('File:Goldenes Horn (Bol, Brac) IMG 8302.jpg', 'Stranda Zlatni Rat ved Bol på Brač'),  # automatisk, ikke sett på
    ],
    'kotor': [
        ('File:Monasterio de San Jorge, Perast, Bahía de Kotor, Montenegro, 2014-04-19, DD 21.JPG', 'Klosterøya St. George utenfor Perast i Kotorbukta'),  # automatisk, ikke sett på
        ('File:Budva (26871774051).jpg', 'Budva ved Adriaterhavet'),  # automatisk, ikke sett på
        ('File:Kotor-Montenegro-Scurda.jpg', 'Elva Škurda langs bymuren i Kotor'),  # automatisk, ikke sett på
    ],
    'istanbul': [
        ('File:Bazaar Kapalıçarşı in Istanbul, 15.jpg', 'Overdekkede gater i Grand Bazaar i Istanbul'),  # automatisk, ikke sett på
        ('File:Yavuz Sultan Selim Bridge (30881432865).jpg', 'Yavuz Sultan Selim-broen over Bosporos'),  # automatisk, ikke sett på
        ('File:GALATA KULESİ.jpg', 'Galatatårnet i Istanbul'),  # automatisk, ikke sett på
    ],
    'antalya': [
        ('File:Falezlerden Antalya Konyaaltı Plajına doğru bir görünüm.jpg', 'Konyaaltı-stranda sett fra klippene i Antalya'),  # automatisk, ikke sett på
        ('File:Aspendos Basilica Antalya Turkey.jpg', 'Ruinene av basilikaen i Aspendos'),  # automatisk, ikke sett på
        ('File:Side - Vespasian Gate.jpg', 'Vespasian-porten i oldtidsbyen Side'),  # automatisk, ikke sett på
    ],
    'helsinki': [
        ('File:Suomenlinna.jpg', 'Festningsmurer på Suomenlinna ved innseilingen'),
        ('File:Helsinki July 2013-27a.jpg', 'Den hvite domkirken i Helsinki'),
        ('File:Market Square in Helsinki, Finland, 2024 May.jpg', 'Torget og havna i Helsinki med båter'),
    ],
    'rovaniemi': [
        ('File:Arktikum and Northern Lights.jpg', 'Nordlys over glassgangen til Arktikum'),
        ('File:Северный олень в упряжке.jpg', 'Rein med slede ved en gamme i snøen'),
        ('File:Floresta na Lapônia Finlandesa.jpg', 'Snøtunge grantrær i Lappland'),
    ],
    'levi': [
        ('File:Gondola in Levi, Finland.jpg', 'Gondolheisen over snødekt skog i Levi'),
        ('File:Pallastunturi.jpg', 'Snødekt fjellvidde på Pallastunturi'),
        ('File:Levi - Snowmobiles Safari.JPG', 'Snøscootere på en frossen myr i Levi'),
    ],
    'saariselka': [
        ('File:Paratiisikuru waterfall.JPG', 'Foss i kløfta Paratiisikuru i Urho Kekkonens nasjonalpark'),
        ('File:Rumakurun Tupa.jpg', 'Ødestue av tømmer ved Rumakuru'),
    ],
    'ruka': [
        ('File:FI-Oulanka NP1.jpg', 'Stryk og en gammel mølle i Oulanka nasjonalpark'),
        ('File:Ruka.JPG', 'Skibakke på Rukatunturi i solnedgang'),
        ('File:Snow-covered fir trees.jpg', 'Snøkledde grantrær mot blå himmel'),
    ],
    'salen': [
        ('File:Sunset and snow in Sälen.JPG', 'Rosa solnedgang over snø og fjell i Sälen'),
        ('File:Northern lights in Lindvallen - Flickr - Joakim Berndes.jpg', 'Nordlys over Lindvallen i Sälen'),
        ('File:Högfjället Sälen.JPG', 'Högfjället i Sälen'),
    ],
    'goteborg': [
        ('File:Lisebergsportal kväll.jpg', 'Inngangsporten til Liseberg om kvelden'),
        ('File:Feskekôrka, 2019 (04).jpg', 'Fiskehallen Feskekôrka ved kanalen'),
        ('File:Göteborg Archipelago.JPG', 'Skjærgården utenfor Göteborg'),
    ],
    'brussel': [
        ('File:Atomium sphere (DSCF1211).jpg', 'En av kulene på Atomium sett nedenfra'),
        ('File:Brügge Blick vom Belfried 4.jpg', 'Takene i Brugge sett fra klokketårnet'),
        ('File:Graslei gent avondlicht.jpg', 'Laugshusene langs Graslei i Gent speiler seg i elva'),
    ],
    'bordeaux': [
        ('File:1 Saint-Émilion aerial pano 2016.jpg', 'Saint-Émilion omgitt av vinmarker, sett fra lufta'),
        ('File:DunePyla.JPG', 'Sanddynen Dune du Pilat mellom havet og skogen'),
        ('File:Cathédrale St André Bordeaux 3.jpg', 'Katedralen Saint-André i Bordeaux'),
    ],
    'lyon': [
        ('File:Principale artère du quartier médiéval et Renai.jpg', 'Restauranter i en gate i Vieux Lyon om kvelden'),
        ('File:Colline-de-la-croix-rousse-.jpg', 'Fargerike hus i Croix-Rousse over Saône'),
        ('File:Lyon-Basilique-de-Fourvières.jpg', 'Basilikaen Notre-Dame de Fourvière'),
    ],
    'korsika': [
        ('File:02 Calanche Piana.jpg', 'Røde granittklipper i Calanche de Piana over havet'),
        ('File:Corsica Ajaccio Golfe Plage du Ricanto.jpg', 'Lang sandstrand i Ajaccio-bukta'),
    ],
    'munchen': [
        ('File:Schloss Neuschwanstein (45 mm).jpg', 'Slottet Neuschwanstein på en skogkledd kolle'),
        ('File:Munich - Viktualienmarkt.jpg', 'Frukt og grønnsaker i en bod på Viktualienmarkt'),
        ('File:Fall foliage, English Garden, Munich.jpg', 'Høstløv langs en bekk i Englischer Garten'),
    ],
    'hamburg': [
        ('File:Elbphilharmonie 2025.jpg', 'Elbphilharmonie på kaia i HafenCity'),
        ('File:Hamburg, Landungsbrücken -- 2016 -- 3131-7.jpg', 'Landungsbrücken ved Elben med klokketårnet'),
        ('File:Burchardkai-Nacht-(Hamburg)-msu-2021-4873-.jpg', 'Containerhavna Burchardkai opplyst om natta'),
    ],
    'salzburg': [
        ('File:Hallstatt - Zentrum .JPG', 'Hallstatt mellom innsjøen og fjellet'),
        ('File:Salzburg (48489551981).jpg', 'Gamlebyen i Salzburg ved Salzach med Alpene bak'),
        ('File:Plaza residencial, Salzburgo, Austria, 2019-05-19, DD 07.jpg', 'Residenzplatz med fontenen og klokketårnet'),
    ],
    'innsbruck': [
        ('File:Goldenes Dachl 3950109736 571225b427 b.jpg', 'Folk foran Goldenes Dachl i gamlebyen'),
        ('File:AUT Hall in Tirol, Burg Hasegg 004.jpg', 'Hall in Tirol med Burg Hasegg og fjellene bak'),
        ('File:Schloss Ambras - panoramio (2).jpg', 'Renessanseslottet Ambras med hagen foran'),
    ],
    'ljubljana': [
        ('File:Lake Bohinj.jpg', 'Innsjøen Bohinj mellom skogkledde fjell'),
        ('File:Postojna (22206343750).jpg', 'Dryppsteiner i Postojna-grotta'),
        ('File:Up on the Castle (18056458349).jpg', 'Borggården i Ljubljana slott'),
    ],
    'riga': [
        ("File:Views from St. Peter's Church Spire, Riga 20180808-2.jpg", 'Gamlebyen i Riga og Daugava sett fra tårnet i Peterskirken'),
        ('File:Riga Dom 02.JPG', 'Domkirken i Riga'),
        ('File:Riga marché.JPG', 'Grønnsaksboder inne i en av hallene på Sentralmarkedet'),
    ],
    'vilnius': [
        ('File:Gedimino pilis by Augustas Didzgalvis.jpg', 'Gediminas-tårnet på borghøyden over Vilnius'),
        ('File:Traku pilis by Augustas Didzgalvis.jpg', 'Borgen i Trakai på en øy i innsjøen ved soloppgang'),
        ('File:Vilnius Cathedral Exterior 2, Vilnius, Lithuania - Diliff.jpg', 'Katedralen og det frittstående klokketårnet i Vilnius'),
    ],
    'warszawa': [
        ('File:Castle Square (22291p).jpg', 'Slottsplassen med Sigismund-søylen og Kongeslottet'),
        ('File:Pałac Myślewicki w Warszawie 2019.jpg', 'Myślewicki-palasset i Łazienki-parken'),
        ('File:Warszawa, ul. Nowomiejska, Barbakan 20170516 007.jpg', 'Barbakanen i bymuren rundt gamlebyen'),
    ],
    'gdansk': [
        ('File:2025-04 Gdańsk Brama Żuraw (4).jpg', 'Middelalderkranen Żuraw ved Motława'),
        ('File:Sopot Molo and main square 2024 aerial.jpg', 'Moloen og torget i Sopot sett fra lufta'),
        ('File:Gdańsk Main Town Hall 2015 001.jpg', 'Gata Długa med rådhustårnet'),
    ],
    'bratislava': [
        ('File:Hlavné námestie-The napoleonic soldier, Old Town Hall and Roland Fountain-Bratislava.JPG', 'Hovedtorget Hlavné námestie i gamlebyen'),
        ('File:Devin02.jpg', 'Borgruinen Devín på klippen'),
        ('File:Bratislava - Most SNP (b).JPG', 'Most SNP med UFO-tårnet over Donau'),
    ],
    'madrid': [
        ('File:Atardece en El Retiro, Madrid (15457435472).jpg', 'Solnedgang over hagene i Retiro-parken'),
        ('File:Toledo (37737041515).jpg', 'Toledo over elva Tajo'),
        ('File:Puerta de Alcalá, Madrid, España, 2017-05-18, DD 14.jpg', 'Puerta de Alcalá'),
    ],
    'valencia': [
        ('File:Puerta de los Serranos, Valencia, España, 2014-06-30, DD 86.JPG', 'Byporten Torres de Serranos'),
        ('File:Malvarrosa Beach, Valencia, Spain (29812271043).jpg', 'Folk på strandpromenaden ved Malvarrosa'),
        ("File:L'Umbracle, Valencia, Spain - Jan 2007.jpg", "Palmer under buene i L'Umbracle"),
    ],
    'ibiza': [
        ('File:Cap de Barbaria, Formentera 02.jpg', 'Fyret på Cap de Barbaria på Formentera'),
    ],
    'menorca': [
        ('File:CiutadellaPort.jpg', 'Havna i Ciutadella på Menorca'),  # automatisk, ikke sett på
        ('File:Illa del Rei, Mao 2011.jpg', 'Øya Illa del Rei i havna i Maó'),  # automatisk, ikke sett på
        ('File:Cala Galdana (30097216346).jpg', 'Viken Cala Galdana på Menorca'),  # automatisk, ikke sett på
    ],
    'lanzarote': [
        ('File:Manto de la Virgen.jpg', 'Vulkankrateret Manto de la Virgen i Timanfaya'),  # automatisk, ikke sett på
        ('File:Haría - MNLC - LZ-1 - Jameos del Agua 12 ies.jpg', 'Jameos del Agua i Haría på Lanzarote'),  # automatisk, ikke sett på
        ('File:Lanzarote 1 Luc Viatour.jpg', 'Papagayo-stranda på Lanzarote'),  # automatisk, ikke sett på
    ],
    'fuerteventura': [
        ('File:Cofete - View from Pico de la Zarza.jpg', 'Landsbyen Cofete på Jandía sett fra Pico de la Zarza'),  # automatisk, ikke sett på
        ('File:+ Betancuria war früher die Hauptstadt der Insel Fuerteventura. 12.jpg', 'Betancuria, den gamle hovedstaden på Fuerteventura'),  # automatisk, ikke sett på
        ('File:Playa de Cofete - El Cofete - Jandia - Fuerteventura - 08.jpg', 'Stranda ved Cofete på Jandía'),  # automatisk, ikke sett på
    ],
    'milano': [
        ('File:Milan Cathedral from Piazza del Duomo.jpg', 'Domkirken i Milano sett fra Piazza del Duomo'),  # automatisk, ikke sett på
        ('File:Galleria Milano (179532365).jpeg', 'Galleria Vittorio Emanuele II i Milano'),  # automatisk, ikke sett på
        ('File:Naviglio Grande, Milano.jpg', 'Kanalen Naviglio Grande i Milano'),  # automatisk, ikke sett på
    ],
    'bologna': [
        ('File:Cmglee Bologna Torre Garisenda from Torre Asinelli.jpg', 'Torre Garisenda sett fra Torre degli Asinelli i Bologna'),  # automatisk, ikke sett på
        ('File:Portici-1.jpg', 'Buegang i Bologna'),  # automatisk, ikke sett på
        ('File:Santuario della Beata Vergine di San Luca.jpg', 'Helligdommen San Luca på Colle della Guardia over Bologna'),  # automatisk, ikke sett på
    ],
    'sardinia': [
        ('File:Isola Tavolara.jpg', 'Øya Tavolara sett fra lufta'),  # automatisk, ikke sett på
        ('File:Tavolara 1.JPG', 'Tavolara sett fra Cala Ginepro ved San Teodoro'),  # automatisk, ikke sett på
    ],
    'palermo': [
        ('File:Palermo 0613 2013.jpg', 'Quattro Canti og Via Maqueda i Palermo'),  # automatisk, ikke sett på
        ('File:MonrealeCathedral-pjt1.jpg', 'Katedralen i Monreale'),  # automatisk, ikke sett på
        ('File:Il golfo di Mondello.jpg', 'Mondello-bukta sett fra Monte Pellegrino'),  # automatisk, ikke sett på
    ],
    'como': [
        ('File:Varenna 20260811.jpg', 'Varenna sett fra Comosjøen'),  # automatisk, ikke sett på
        ('File:Tremezzina - Villa del Balbianello - 2024-09-08 16-26-39 007.jpg', 'Villa del Balbianello ved Comosjøen'),  # automatisk, ikke sett på
        ('File:Monte San Primo - lago di Como.jpg', 'Monte San Primo mellom de to armene av Comosjøen'),  # automatisk, ikke sett på
    ],
    'puglia': [
        ('File:Alberobello con il drone.jpg', 'Trulli-husene i Alberobello sett fra lufta'),  # automatisk, ikke sett på
        ('File:Ostuni col drone.jpg', 'Den hvite gamlebyen i Ostuni sett fra lufta'),  # automatisk, ikke sett på
        ('File:Monopoli Cathedral the Basilica of the Madonna della Madia Dec062021 02.jpg', 'Katedralen i Monopoli'),  # automatisk, ikke sett på
    ],
    'korfu': [
        ('File:Stgeorgetemple.jpg', 'St. George-kirken i den gamle festningen i Korfu by'),  # automatisk, ikke sett på
        ('File:Sidari Monastery (Corfu).JPG', 'Hagen ved klosteret i Sidari på Korfu'),  # automatisk, ikke sett på
        ('File:MountPantokrator.jpg', 'Fjellet Pantokrator på Korfu'),  # automatisk, ikke sett på
    ],
    'zakynthos': [
        ('File:Navagio Beach aerial Zakynthos Greece (46470564281).jpg', 'Navagio-stranda sett fra lufta'),  # automatisk, ikke sett på
        ('File:Zakintos - panorama.jpg', 'Zakynthos by sett fra festningen'),  # automatisk, ikke sett på
        ('File:Elation 290 91, Greece - panoramio (39).jpg', 'Landskap ved Elation på Zakynthos'),  # automatisk, ikke sett på
    ],
    'bodrum': [
        ('File:Sunset over Bodrum I.jpg', 'Solnedgang over Bodrum'),  # automatisk, ikke sett på
        ('File:Koyunbaba, 48970 Gümüşlük-Bodrum-Muğla, Turkey - panoramio (7).jpg', 'Kysten ved Koyunbaba nær Gümüşlük'),  # automatisk, ikke sett på
        ('File:Yalıkavak bay, taken from hilltop to the south, Sept 2011.jpg', 'Yalıkavak-bukta sett fra en høyde i sør'),  # automatisk, ikke sett på
    ],
    'tirana': [
        ('File:Pyramid of Tirana October 2023.jpg', 'Pyramiden i Tirana med høyhus bak'),  # automatisk, ikke sett på
        ('File:Tirana gjate festave (1).jpg', 'Tirana i festpynt'),  # automatisk, ikke sett på
        ('File:Mali i Dajtit.jpg', 'Fjellet Dajti ved Tirana'),  # automatisk, ikke sett på
    ],
    'sarande': [
        ('File:Amphitheatre of Butrint 2009.jpg', 'Teateret i oldtidsbyen Butrint'),  # automatisk, ikke sett på
        ('File:Ksamil albania 2016.jpg', 'Kysten ved Ksamil'),  # automatisk, ikke sett på
        ('File:Albania – Piqeras.jpg', 'Landsbyen Piqeras på kysten sør i Albania'),  # automatisk, ikke sett på
    ],
    'bansko': [
        ('File:Bansko in the winter 01.jpg', 'Skianlegget i Bansko om vinteren'),  # automatisk, ikke sett på
        ('File:Pirin - Gergiyski ezera - IMG 4439.jpg', 'Gergijski-sjøene i Pirin nasjonalpark'),  # automatisk, ikke sett på
        ('File:Rila Monastery, August 2013.jpg', 'Rila-klosteret'),  # automatisk, ikke sett på
    ],
}
