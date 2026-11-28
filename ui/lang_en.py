"""English UI strings (keys are the Polish source strings passed to tr()).

Regenerate the list of missing keys with:  python tools/extract_strings.py
"""

EN: dict[str, str] = {
    'Porównuj nagrania: wczytaj pliki CSV zapisane przez program lub zrób migawkę bieżącej sesji. Przebiegi są wyrównane do początku (czas względny), a histogram pokazuje, jak często występowały dane wartości – np. prąd spoczynku vs. szczyty.':
        'Compare recordings: load CSV files saved by this app or take a snapshot of the current session. Traces are aligned to their start (relative time) and the histogram shows how often each value occurred – e.g. idle current vs. peaks.',
    'Zaznacz pola wyboru, aby pokazać/ukryć przebieg. Kolor odpowiada linii na wykresie.':
        'Tick the boxes to show/hide a trace. The colour matches the line on the chart.',
    'Wczytaj nagranie CSV (z nagrywania lub eksportu)':
        'Load a CSV recording (from recording or export)',
    'Kopia bieżącej historii z wykresu na żywo (razem ze znacznikami)':
        'Copy of the current live-chart history (including markers)',
    'Usuń zaznaczony przebieg z listy':
        'Remove the selected trace from the list',
    'Pokaż znaczniki':
        'Show markers',
    'Wielkość':
        'Quantity',
    'Która wielkość jest rysowana i analizowana':
        'Which quantity is plotted and analysed',
    'Przedziały histogramu':
        'Histogram bins',
    'Na ile przedziałów podzielić zakres wartości w histogramie':
        'How many bins to split the value range into',
    'czas od początku nagrania':
        'time since start of recording',
    'udział czasu':
        'share of time',
    'Wczytaj nagrania CSV':
        'Load CSV recordings',
    'Sesja {t}':
        'Session {t}',
    '+ CSV…':
        '+ CSV…',
    '📸 Migawka sesji':
        '📸 Session snapshot',
    'Usuń':
        'Remove',
    'Prąd [A]':
        'Current [A]',
    'Napięcie [V]':
        'Voltage [V]',
    'Moc [W]':
        'Power [W]',
    'Nazwa':
        'Name',
    'Czas [s]':
        'Time [s]',
    'Próbki':
        'Samples',
    'Średnia':
        'Mean',
    'Min':
        'Min',
    'Max':
        'Max',
    'Brak danych':
        'No data',
    'Przebieg zawiera za mało próbek.':
        'The trace contains too few samples.',
    'Wykres na żywo jest pusty.':
        'The live chart is empty.',
    'Błąd':
        'Error',
    'Nie udało się wczytać {f}:\n{e}':
        'Could not load {f}:\n{e}',
    '■ Stop':
        '■ Stop',
    'Przerywa zadanie (Esc dodatkowo od razu wyłącza wyjście).':
        'Stops the task (Esc also switches the output off immediately).',
    'Gotowy':
        'Ready',
    'Brak połączenia':
        'Not connected',
    'Najpierw połącz się z zasilaczem.':
        'Connect to the power supply first.',
    'Zadanie w toku':
        'Task in progress',
    'Trwa już inne zadanie automatyczne: {name}.\nZatrzymaj je najpierw.':
        'Another automated task is already running: {name}.\nStop it first.',
    'Błąd: {e}':
        'Error: {e}',
    'Przerwano':
        'Aborted',
    'Zakończono':
        'Finished',
    'Emulator akumulatora':
        'Battery emulator',
    'Ładowarka':
        'Charger',
    'Zasilacz udaje akumulator: napięcie wyjściowe spada zgodnie z krzywą rozładowania wybranej chemii, w miarę jak podłączone urządzenie pobiera ładunek, oraz chwilowo przy dużym prądzie (rezystancja wewnętrzna). Pozwala sprawdzić zachowanie urządzenia przy słabnącej baterii.':
        'The supply pretends to be a battery: the output voltage follows the discharge curve of the selected chemistry as the connected device draws charge, and sags momentarily under high current (internal resistance). Lets you test how a device behaves on a weakening battery.',
    'Akumulator':
        'Battery',
    'Chemia':
        'Chemistry',
    'Typ ogniwa – określa krzywą napięcia w funkcji naładowania (OCV).':
        'Cell type – defines the voltage vs. state-of-charge curve (OCV).',
    'Ogniwa szeregowo':
        'Cells in series',
    'Liczba ogniw połączonych szeregowo (np. 2 dla pakietu 2S 7.4 V). Napięcie pakietu nie może przekroczyć maksimum zasilacza.':
        'Number of cells in series (e.g. 2 for a 2S 7.4 V pack). The pack voltage must not exceed the supply maximum.',
    'Pojemność':
        'Capacity',
    'Pojemność emulowanego akumulatora.':
        'Capacity of the emulated battery.',
    'Naładowanie początkowe':
        'Initial charge',
    'Stan naładowania (SoC) na starcie emulacji.':
        'State of charge (SoC) at the start of the emulation.',
    'Rezystancja wewn.':
        'Internal resistance',
    'Rezystancja wewnętrzna całego pakietu. Przy poborze prądu I napięcie spada o I·R – tak jak w prawdziwej baterii przy nagłym obciążeniu. Ustawiana automatycznie po zmianie chemii/ogniw.':
        'Internal resistance of the whole pack. Drawing current I lowers the voltage by I·R – just like a real battery under a sudden load. Set automatically when chemistry/cells change.',
    'Limit prądu':
        'Current limit',
    'Ograniczenie prądowe zasilacza w czasie emulacji (bezpiecznik).':
        'Supply current limit during the emulation (fuse).',
    'Przyspieszenie czasu':
        'Time acceleration',
    'Mnożnik zużycia ładunku. Przy 60× każda minuta pracy zużywa ładunek jak godzina – rozładowanie trwa 60 razy krócej.':
        'Charge consumption multiplier. At 60× every minute of operation uses as much charge as an hour – the discharge is 60 times shorter.',
    'Po rozładowaniu':
        'When empty',
    'Co zrobić przy 0 %: odciąć zasilanie jak zabezpieczenie BMS albo pozostawić minimalne napięcie ogniwa.':
        'What to do at 0 %: cut the power like a BMS protection or keep the minimum cell voltage.',
    'SoC %p%':
        'SoC %p%',
    'Stan naładowania emulowanego akumulatora':
        'State of charge of the emulated battery',
    'Krzywa rozładowania wybranej chemii':
        'Discharge curve of the selected chemistry',
    'SoC {s} % · {v} V · {i} mA':
        'SoC {s} % · {v} V · {i} mA',
    '⚠ Ładowanie akumulatorów wymaga nadzoru. Sprawdź chemię i liczbę ogniw – zbyt wysokie napięcie może uszkodzić akumulator lub spowodować pożar. Zasilacz nie potrafi rozładowywać, a wiele zasilaczy nie blokuje prądu wstecznego – odłącz akumulator po zakończeniu.':
        '⚠ Charging batteries requires supervision. Check the chemistry and cell count – too high a voltage can damage the battery or cause a fire. The supply cannot discharge, and many supplies do not block reverse current – disconnect the battery when finished.',
    'Profil ładowania':
        'Charge profile',
    'Ładowanie wstępne głęboko rozładowanych ogniw':
        'Pre-charge deeply discharged cells',
    'Wybór ustawia typowe napięcie końcowe, prąd ładowania i prąd zakończenia.':
        'Selecting sets the typical end voltage, charge current and termination current.',
    'Liczba ogniw połączonych szeregowo w pakiecie.':
        'Number of cells connected in series in the pack.',
    'Pojemność nominalna – na jej podstawie liczony jest prąd (C = pojemność w Ah).':
        'Nominal capacity – the charge current is derived from it (C = capacity in Ah).',
    'Prąd ładowania':
        'Charge current',
    'Prąd w fazie CC. Typowo 0.5 C dla Li-ion (1 A dla ogniwa 2000 mAh).':
        'Current during the CC phase. Typically 0.5 C for Li-ion (1 A for a 2000 mAh cell).',
    'Napięcie końcowe / ogniwo':
        'End voltage / cell',
    'Napięcie fazy CV na jedno ogniwo (Li-ion 4.20 V, LiFePO4 3.60 V, Pb 2.40 V). Dla NiMH to tylko górne ograniczenie – ładowanie kończy się po wykryciu −ΔV.':
        'CV phase voltage per cell (Li-ion 4.20 V, LiFePO4 3.60 V, Pb 2.40 V). For NiMH it is only an upper limit – charging ends when −ΔV is detected.',
    'Prąd zakończenia':
        'Termination current',
    'Gdy w fazie CV prąd spadnie poniżej tej wartości, ładowanie się kończy (typowo C/10 – C/20).':
        'When the current in the CV phase drops below this value, charging ends (typically C/10 – C/20).',
    'Limit czasu':
        'Time limit',
    'Bezpiecznik czasowy – ładowanie zostanie przerwane po tym czasie.':
        'Safety timer – charging is aborted after this time.',
    'Po naładowaniu':
        'After charging',
    'Podtrzymanie utrzymuje niższe napięcie (dla akumulatorów kwasowych).':
        'Float keeps a lower voltage applied (for lead-acid batteries).',
    'CC – ładowanie stałym prądem, napięcie rośnie. CV – napięcie osiągnęło wartość końcową, prąd maleje.':
        'CC – constant-current charging, voltage rises. CV – the voltage reached the end value, current decreases.',
    'CC/CV':
        'CC/CV',
    'CC z detekcją −ΔV':
        'CC with −ΔV detection',
    '{mode}: {i} A do {v} V (pakiet {n}S), koniec przy {t} A.':
        '{mode}: {i} A up to {v} V ({n}S pack), stop at {t} A.',
    'Potwierdź ładowanie':
        'Confirm charging',
    'Chemia: {c}\nOgniwa: {n}S\nNapięcie końcowe: {v} V\nPrąd ładowania: {i} A\n\nCzy parametry zgadzają się z podłączonym akumulatorem?':
        'Chemistry: {c}\nCells: {n}S\nEnd voltage: {v} V\nCharge current: {i} A\n\nDo these parameters match the connected battery?',
    'czas':
        'time',
    'Wyłącz wyjście (odcięcie BMS)':
        'Switch output off (BMS cut-off)',
    'Trzymaj napięcie minimalne':
        'Hold the minimum voltage',
    '▶ Start emulacji':
        '▶ Start emulation',
    'Włącza wyjście i zaczyna emulować akumulator':
        'Switches the output on and starts emulating the battery',
    'Za wysokie napięcie':
        'Voltage too high',
    'Pakiet {n}× {c} ma do {v} V, a zasilacz daje maks. {m} V.':
        'A {n}× {c} pack reaches {v} V, but the supply delivers max. {m} V.',
    'Wyłącz wyjście':
        'Switch output off',
    'Podtrzymanie (float)':
        'Float',
    'Jeśli napięcie ogniwa jest bardzo niskie, najpierw ładuj prądem C/10 aż do bezpiecznego poziomu.':
        'If the cell voltage is very low, charge at C/10 first until it reaches a safe level.',
    '▶ Start ładowania':
        '▶ Start charging',
    'Po potwierdzeniu parametrów włącza ładowanie':
        'Starts charging after you confirm the parameters',
    'Napięcie ładowania {v} V przekracza maksimum zasilacza {m} V.':
        'Charge voltage {v} V exceeds the supply maximum of {m} V.',
    'U spoczynkowe (OCV)':
        'Open-circuit voltage (OCV)',
    'Napięcie akumulatora bez obciążenia dla bieżącego SoC':
        'Battery voltage without load for the current SoC',
    'U na zaciskach':
        'Terminal voltage',
    'OCV minus spadek na rezystancji wewnętrznej – to napięcie ustawia zasilacz':
        'OCV minus the drop on the internal resistance – this is what the supply outputs',
    'Prąd obciążenia':
        'Load current',
    'Zużyty ładunek':
        'Charge used',
    'Uwzględnia przyspieszenie czasu':
        'Includes time acceleration',
    'Czas rzeczywisty':
        'Real time',
    'Pozostało (szac.)':
        'Remaining (est.)',
    'Czas rzeczywisty do rozładowania przy dotychczasowym średnim prądzie':
        'Real time until empty at the average current so far',
    'Napięcie':
        'Voltage',
    'Prąd':
        'Current',
    'Wyjście zostało wyłączone – emulacja przerwana':
        'The output was switched off – emulation stopped',
    'Naładowano':
        'Charged',
    'Ładunek dostarczony do akumulatora':
        'Charge delivered to the battery',
    '% pojemności':
        '% of capacity',
    'Dostarczony ładunek względem pojemności nominalnej':
        'Delivered charge relative to the nominal capacity',
    'Czas':
        'Time',
    'Energia':
        'Energy',
    'Wyjście wyłączone (zabezpieczenie {p}) – ładowanie przerwane':
        'Output switched off (protection {p}) – charging stopped',
    'Przekroczono limit czasu – ładowanie przerwane':
        'Time limit exceeded – charging stopped',
    'Akumulator rozładowany – wyjście odcięte (zużyto {m} mAh)':
        'Battery empty – output cut off ({m} mAh used)',
    'Akumulator nie osiąga napięcia ładowania wstępnego – możliwe uszkodzenie':
        'The battery does not reach the pre-charge voltage – it may be damaged',
    'Wykryto −ΔV – naładowano {m} mAh':
        '−ΔV detected – charged {m} mAh',
    'Naładowano – prąd spadł poniżej {t} A ({m} mAh)':
        'Charged – current dropped below {t} A ({m} mAh)',
    'Wybierz port i kliknij Połącz (lub uruchom tryb Demo).':
        'Select a port and click Connect (or start the Demo mode).',
    'Połączenie':
        'Connection',
    'Port szeregowy zasilacza. DPS-150 podłączony przez USB widoczny jest jako port COM (Windows) lub /dev/ttyACM* (Linux). „Demo” uruchamia wbudowany symulator.':
        'Serial port of the supply. A DPS-150 connected over USB shows up as a COM port (Windows) or /dev/ttyACM* (Linux). “Demo” starts the built-in simulator.',
    'Odśwież listę portów':
        'Refresh the port list',
    'Połącz':
        'Connect',
    'Małe okno z odczytami, zawsze na wierzchu – przydatne, gdy pracujesz w innym programie':
        'Small always-on-top window with readings – handy while working in another application',
    'Język interfejsu (wymaga ponownego uruchomienia programu)':
        'Interface language (requires restarting the application)',
    'Zmierzone napięcie wyjściowe. Pasek: wartość względem maksimum, kreska – nastawa.':
        'Measured output voltage. Bar: value relative to the maximum, tick – set point.',
    'Zmierzony prąd wyjściowy. Pasek: wartość względem maksimum, kreska – ograniczenie prądu.':
        'Measured output current. Bar: value relative to the maximum, tick – current limit.',
    'Moc oddawana do obciążenia (U × I).':
        'Power delivered to the load (U × I).',
    'Nastawa napięcia':
        'Voltage set point',
    'Ograniczenie prądu':
        'Current limit',
    'Napięcie, które zasilacz utrzymuje na wyjściu (w trybie CV).':
        'Voltage the supply keeps at the output (in CV mode).',
    'Maksymalny prąd. Gdy obciążenie chce więcej, zasilacz obniża napięcie i przechodzi w tryb CC.':
        'Maximum current. When the load wants more, the supply lowers the voltage and switches to CC mode.',
    'Pamięci M1–M6':
        'Memories M1–M6',
    'Pomiar energii':
        'Energy metering',
    'Zasilacz sam sumuje oddany ładunek i energię, gdy wyjście jest włączone.':
        'The supply itself totals the delivered charge and energy while the output is on.',
    'Wyłącza i ponownie włącza licznik (zeruje go w zasilaczu)':
        'Switches the counter off and on again (resets it in the supply)',
    'Zabezpieczenia':
        'Protections',
    'Po zadziałaniu zabezpieczenia wyjście zostaje wyłączone – włącz je ponownie przyciskiem.':
        'When a protection trips, the output is switched off – switch it on again with the button.',
    'Urządzenie i aplikacja':
        'Device and application',
    'Jasność':
        'Brightness',
    'Jasność wyświetlacza zasilacza (1–15).':
        'Brightness of the supply display (1–15).',
    'Głośność':
        'Volume',
    'Głośność sygnałów dźwiękowych zasilacza (0 = cisza).':
        'Volume of the supply beeps (0 = silent).',
    'Info':
        'Info',
    'Model oraz wersje sprzętu i oprogramowania odczytane z zasilacza.':
        'Model and hardware/firmware versions read from the supply.',
    'Język / Language':
        'Language / Język',
    'Pobiera z zasilacza wszystkie nastawy, pamięci i progi zabezpieczeń (F5).':
        'Reads all set points, memories and protection thresholds from the supply (F5).',
    'Symulator (tryb Demo)':
        'Simulator (Demo mode)',
    'Obciążenie':
        'Load',
    'Rodzaj symulowanego obciążenia. Impulsy – do wypróbowania profilera, akumulator – do wypróbowania ładowarki.':
        'Type of the simulated load. Pulses – to try the profiler, battery – to try the charger.',
    'Rezystancja obciążenia':
        'Load resistance',
    'Rezystancja symulowanego odbiornika. W trybie impulsów to rezystancja w uśpieniu (aktywnie jest 10× mniejsza).':
        'Resistance of the simulated load. In pulse mode it is the sleep resistance (10× lower when active).',
    'Dioda szeregowo (Vf)':
        'Series diode (Vf)',
    'Napięcie przewodzenia diody (np. LED 2.0 V) szeregowo z obciążeniem – do wypróbowania krzywej I-U.':
        'Forward voltage of a diode (e.g. LED 2.0 V) in series with the load – to try the I-V curve.',
    'Skróty klawiszowe':
        'Keyboard shortcuts',
    'Telemetria i zapytania o pomiar (ok. 10 na sekundę) – domyślnie ukryte, żeby nie zasłaniały innych ramek.':
        'Telemetry and measurement polls (~10 per second) – hidden by default so they do not drown other frames.',
    '⏸ Pauza':
        '⏸ Pause',
    'Wyczyść':
        'Clear',
    'TX – ramki wysłane do zasilacza, RX – odebrane. Po strzałce: zdekodowana zawartość.':
        'TX – frames sent to the supply, RX – received. After the arrow: decoded content.',
    'Ramka hex bez sumy, np.  F1 A1 DE 01 00   (suma kontrolna doliczana)':
        'Hex frame without checksum, e.g.  F1 A1 DE 01 00   (checksum is appended)',
    'Własna ramka w hex. Jeśli pominiesz ostatni bajt (sumę kontrolną), zostanie dopisany automatycznie.':
        'Custom frame in hex. If you omit the last byte (checksum), it is appended automatically.',
    'Wyślij':
        'Send',
    'Pokaż okno':
        'Show window',
    'Mini-okno':
        'Mini window',
    'Zakończ':
        'Quit',
    '🧪 Demo (symulator)':
        '🧪 Demo (simulator)',
    'Połączono z {p}':
        'Connected to {p}',
    'Rozłączono':
        'Disconnected',
    'Połączenie przerwane':
        'Connection lost',
    '⚠ Zadziałało zabezpieczenie {p} – wyjście wyłączone':
        '⚠ Protection {p} tripped – output switched off',
    'Zapisz bieżące nastawy do M{n}':
        'Store current set points to M{n}',
    'Edytuj M{n}…':
        'Edit M{n}…',
    'Zastosowano profil „{n}”':
        'Applied profile “{n}”',
    'Zapisano {k} = {v}':
        'Saved {k} = {v}',
    '🗗 Mini':
        '🗗 Mini',
    'Moc':
        'Power',
    'tryb':
        'mode',
    'CV – stałe napięcie (prąd poniżej limitu). CC – stały prąd: obciążenie chce więcej, niż pozwala ograniczenie, więc napięcie zostało obniżone.':
        'CV – constant voltage (current below the limit). CC – constant current: the load wants more than the limit allows, so the voltage was lowered.',
    'zabezp.':
        'protect.',
    'Stan zabezpieczeń. OVP – przepięcie, OCP – nadprąd, OPP – nadmiar mocy, OTP – przegrzanie, LVP – za niskie napięcie wejściowe.':
        'Protection state. OVP – over-voltage, OCP – over-current, OPP – over-power, OTP – over-temperature, LVP – input voltage too low.',
    'U wej.':
        'U in',
    'Napięcie zasilania doprowadzone do DPS-150 (z zasilacza sieciowego lub USB-PD).':
        'Supply voltage fed into the DPS-150 (from a mains adapter or USB-PD).',
    'temp.':
        'temp.',
    'Temperatura wewnętrzna zasilacza.':
        'Internal temperature of the supply.',
    'limit':
        'limit',
    'Maksymalne napięcie i prąd, jakie zasilacz może teraz dać (zależą od napięcia wejściowego).':
        'Maximum voltage and current the supply can deliver right now (depends on the input voltage).',
    'pojemność':
        'capacity',
    'Ładunek oddany od włączenia licznika w zasilaczu (karta „Pomiar energii”).':
        "Charge delivered since the supply's counter was enabled (“Energy metering” card).",
    'energia':
        'energy',
    'Energia oddana od włączenia licznika w zasilaczu.':
        "Energy delivered since the supply's counter was enabled.",
    'R obc.':
        'R load',
    'Rezystancja obciążenia policzona jako U / I.':
        'Load resistance calculated as U / I.',
    'zapis':
        'recording',
    'Liczba wierszy zapisanych do pliku CSV.':
        'Number of rows written to the CSV file.',
    'Licznik Ah / Wh w zasilaczu':
        'Ah / Wh counter in the supply',
    'Zeruj':
        'Reset',
    '📈 Wykres':
        '📈 Chart',
    'Wykres napięcia, prądu i mocy na żywo, znaczniki, nagrywanie CSV':
        'Live voltage, current and power chart, markers, CSV recording',
    '🔍 Analiza':
        '🔍 Analysis',
    'Porównywanie nagrań i histogramy':
        'Compare recordings and histograms',
    '⏱ Sekwencer':
        '⏱ Sequencer',
    'Program kroków napięcie/prąd/czas':
        'Program of voltage/current/time steps',
    '〽 Krzywa I-U':
        '〽 I-V curve',
    'Charakterystyka prądowo-napięciowa elementów':
        'Current-voltage characteristic of components',
    '🔋 Emulator aku':
        '🔋 Battery emu',
    'Zasilacz udaje rozładowujący się akumulator':
        'The supply pretends to be a discharging battery',
    '📊 Profiler':
        '📊 Profiler',
    'Profil poboru prądu i szacowanie czasu pracy na baterii':
        'Current consumption profile and battery-life estimate',
    '🔥 Smoke test':
        '🔥 Smoke test',
    'Bezpieczne pierwsze uruchomienie nowej płytki':
        'Safe first power-up of a new board',
    '⚡ Ładowarka':
        '⚡ Charger',
    'Ładowanie akumulatorów CC/CV':
        'CC/CV battery charging',
    '🧩 MCU':
        '🧩 MCU',
    'Zużycie energii etapów pracy mikrokontrolera (log przez UART)':
        "Energy use of the microcontroller's work stages (log over UART)",
    '🛡 Ustawienia':
        '🛡 Settings',
    'Zabezpieczenia, urządzenie, język, symulator':
        'Protections, device, language, simulator',
    '⌨ Konsola':
        '⌨ Console',
    'Podgląd surowych ramek protokołu':
        'Raw protocol frame viewer',
    'OVP – przepięcie':
        'OVP – over-voltage',
    'Wyłącza wyjście, gdy napięcie wyjściowe przekroczy ten próg.':
        'Switches the output off when the output voltage exceeds this threshold.',
    'OCP – nadprąd':
        'OCP – over-current',
    'Wyłącza wyjście, gdy prąd przekroczy ten próg (niezależnie od ograniczenia prądu).':
        'Switches the output off when the current exceeds this threshold (independent of the current limit).',
    'OPP – nadmiar mocy':
        'OPP – over-power',
    'Wyłącza wyjście, gdy moc wyjściowa przekroczy ten próg.':
        'Switches the output off when the output power exceeds this threshold.',
    'OTP – temperatura':
        'OTP – temperature',
    'Wyłącza wyjście przy przegrzaniu zasilacza.':
        'Switches the output off when the supply overheats.',
    'LVP – niskie U wejścia':
        'LVP – low input voltage',
    'Wyłącza wyjście, gdy napięcie zasilania wejściowego spadnie poniżej progu (np. słaby zasilacz USB-PD).':
        'Switches the output off when the input supply voltage drops below the threshold (e.g. a weak USB-PD adapter).',
    'Wyślij próg do zasilacza':
        'Send the threshold to the supply',
    'Odczytaj pełny stan (0xFF)':
        'Read full state (0xFF)',
    'Rezystor':
        'Resistor',
    'Impulsy (MCU budzi się co 2 s)':
        'Pulses (MCU wakes up every 2 s)',
    'Akumulator Li-ion 1S (ładowanie)':
        'Li-ion 1S battery (charging)',
    'brak':
        'none',
    'przełącz wyjście':
        'toggle output',
    'natychmiast wyłącz wyjście i zatrzymaj automatykę':
        'switch output off immediately and stop automation',
    'przywołaj pamięć M1–M6':
        'recall memory M1–M6',
    'wstaw znacznik na wykresie':
        'insert a marker on the chart',
    'nagrywanie CSV':
        'CSV recording',
    'pauza wykresu':
        'pause chart',
    'odczyt pełnego stanu':
        'read full state',
    'Pokaż telemetrię (C0/C3/C4/E2/E3)':
        'Show telemetry (C0/C3/C4/E2/E3)',
    'Brak danych z urządzenia – sprawdź port i czy to DPS-150.':
        'No data from the device – check the port and that it is a DPS-150.',
    'Rozłącz':
        'Disconnect',
    'połączono':
        'connected',
    'rozłączono':
        'disconnected',
    '● {n} wierszy':
        '● {n} rows',
    'Wyjście wyłączone (Esc)':
        'Output switched off (Esc)',
    'Przywołano M{n}':
        'Recalled M{n}',
    'Wyjście jest włączone':
        'Output is on',
    'Profil „{n}” podniesie napięcie do {v} V przy włączonym wyjściu. Kontynuować?':
        'Profile “{n}” will raise the voltage to {v} V while the output is on. Continue?',
    'Zapisz':
        'Save',
    'Błąd połączenia':
        'Connection error',
    'Nie udało się otworzyć {p}:\n{e}':
        'Could not open {p}:\n{e}',
    'za krótka ramka':
        'frame too short',
    'Niepoprawna ramka':
        'Invalid frame',
    'Połączono {t} · próbek: {n} · błędy ramek: {e}':
        'Connected {t} · samples: {n} · frame errors: {e}',
    'pełny stan':
        'full state',
    ' · tryb DEMO':
        ' · DEMO mode',
    'Seria: {n}× · ✓ {ok} · ! {warn} · ✗ {fail}':
        'Series: {n}× · ✓ {ok} · ! {warn} · ✗ {fail}',
    'czas: śr. {a} ms  (min {lo} / max {hi})':
        'time: avg {a} ms  (min {lo} / max {hi})',
    'Ile razy wykonać (każde wywołanie czeka na odpowiedź poprzedniego). ∞ – w pętli, aż do zatrzymania.':
        'How many times to run (each call waits for the previous answer). ∞ – loop until stopped.',
    'Najnowsza wartość każdej wielkości zwróconej przez firmware (komendy i etapy cyklu)':
        'Latest value of every quantity returned by the firmware (commands and duty-cycle stages)',
    'Tabela wartości':
        'Value table',
    'Wykres:':
        'Chart:',
    'Wielkość liczbowa do pokazania na wykresie w czasie':
        'Numeric quantity to plot over time',
    'Wykres wielkości w czasie':
        'Quantity over time',
    'Wykonaj na urządzeniu (ponownie: zatrzymaj serię)':
        'Run on the device (again: stop the series)',
    'Odpowiedź urządzenia: komunikat i zwrócone wartości (można zaznaczyć i skopiować)':
        'Device answer: message and returned values (can be selected and copied)',
    '(brak zwróconych danych)':
        '(no data returned)',
    'śr. {a} · min {lo} · max {hi} · σ {sd}{u}':
        'avg {a} · min {lo} · max {hi} · σ {sd}{u}',
    'Kiedy komenda zakończyła się':
        'When the command finished',
    'Komenda':
        'Command',
    'Nazwa komendy lub etapu':
        'Command or stage name',
    'Arg.':
        'Args',
    'Argumenty wysłane z komendą':
        'Arguments sent with the command',
    'Status':
        'Status',
    'OK / WARN / FAIL zgłoszone przez firmware':
        'OK / WARN / FAIL reported by the firmware',
    'Trwało':
        'Took',
    'Czas od BEGIN do END':
        'Time from BEGIN to END',
    'Ładunek':
        'Charge',
    'Ładunek zużyty przez cały układ w czasie komendy (z pomiarów zasilacza)':
        "Charge used by the whole circuit during the command (from the supply's measurements)",
    'Dane':
        'Data',
    'Wartości zwrócone przez komendę (DATA)':
        'Values returned by the command (DATA)',
    'Komunikat':
        'Message',
    'Komunikat firmware (msg)':
        'Firmware message (msg)',
    'Źródło':
        'Source',
    'Wartość':
        'Value',
    'Odebrano':
        'Received',
    'Argumenty komendy: {a}':
        'Command arguments: {a}',
    'Zatrzymaj bieżącą serię':
        'Stop the current series',
    '■ Zatrzymaj':
        '■ Stop',
    'MCU – nagrywanie czynności':
        'MCU – activity recording',
    'Start: nowe nagranie – od teraz każda czynność MCU trafia na listę, a wykres pokazuje pomiary zasilacza. Stop: zamraża nagranie (można je przeglądać i zapisać).':
        "Start: a new recording – from now on every MCU activity is listed and the chart shows the supply's measurements. Stop: freezes the recording (it can be browsed and saved).",
    'Zakres osi czasu w czasie nagrywania (po zatrzymaniu widać całość)':
        'Time axis span while recording (after stopping the whole recording is shown)',
    'Pokaż także wykres napięcia':
        'Also show the voltage chart',
    'Włącza / wyłącza znaczniki wszystkich pozycji naraz':
        'Turns the markers of all entries on / off at once',
    'Zapisuje nagranie (pomiary zasilacza + znaczniki widocznych pozycji) do tymczasowego CSV i otwiera je w zakładce Analiza':
        'Saves the recording (supply measurements + markers of the visible entries) to a temporary CSV and opens it in the Analysis tab',
    'Zapisuje wszystkie zdarzenia z listy (czas, czynność, wynik, dane) do pliku CSV':
        'Saves every event of the list (time, activity, result, data) to a CSV file',
    'Usuwa nagranie i listę czynności':
        'Removes the recording and the activity list',
    'Naciśnij ● REC, aby zacząć.':
        'Press ● REC to start.',
    'Pole wyboru przy czynności – jej znaczniki na wykresie; przy wielkości – jej przebieg w czasie w osobnym wierszu wykresu':
        'Check box of an activity – its markers on the chart; of a quantity – its course over time in its own chart row',
    'Każda czynność (komenda / etap z tym samym parametrem) zbiera swoje powtórzenia. Zaznacz wielkość liczbową lub logiczną, aby dodać ją do wykresu; tekst jest pokazywany w dymku znacznika.':
        "Every activity (command / stage with the same parameter) gathers its repeats. Check a numeric or boolean quantity to add it to the chart; text is shown in the marker's tooltip.",
    '📍 Znaczniki z układu':
        '📍 Markers from the device',
    'Test wybiórczy {t}':
        'Selective test {t}',
    'Nagranie MCU {t}':
        'MCU recording {t}',
    'Zapisano: {p} – otwarte w Analizie':
        'Saved: {p} – opened in Analysis',
    'Eksport danych':
        'Export data',
    'Zapisano: {p}':
        'Saved: {p}',
    '● REC':
        '● REC',
    'Całość':
        'All',
    'Znaczniki':
        'Markers',
    '📤 Do Analizy':
        '📤 To Analysis',
    'Czynność':
        'Activity',
    'Ostatnio':
        'Last',
    'Zaznaczone – znaczniki tej czynności na wykresie':
        'Checked – markers of this activity on the chart',
    '0/1':
        '0/1',
    'Tekst – pokazywany w dymku znacznika':
        "Text – shown in the marker's tooltip",
    '{m:02d}:{s:02d} · {n} zdarzeń · {k} pozycji · {p} próbek':
        '{m:02d}:{s:02d} · {n} events · {k} entries · {p} samples',
    'Za mało próbek do zapisania.':
        'Not enough samples to save.',
    'Zaznacz, aby pokazać przebieg tej wielkości w osobnym wierszu wykresu (najwyżej 6 naraz)':
        'Check to show this quantity over time in its own chart row (up to 6 at once)',
    'etap cyklu':
        'duty-cycle stage',
    'Zdarzenia MCU':
        'MCU events',
    'Test wybiórczy zakończony – prąd bazowy {b}':
        'Selective test finished – baseline current {b}',
    'Podłącz UART mikrokontrolera (np. ESP32 przez konwerter USB-UART, tylko TX/RX/GND). Aplikacja się wita, a firmware sam przesyła listę swoich etapów z nazwami i opisami. Każdy etap zgłoszony znacznikami BEGIN/END jest liczony na podstawie pomiarów zasilacza: czas, prąd, ładunek i udział.':
        "Connect the microcontroller's UART (e.g. ESP32 through a USB-UART converter, TX/RX/GND only). The app says hello and the firmware sends the list of its stages with names and descriptions. Every stage reported with BEGIN/END markers is measured from the supply's samples: time, current, charge and share.",
    'Połączenie z MCU':
        'MCU connection',
    'Port MCU':
        'MCU port',
    'Port szeregowy konwertera USB-UART podłączonego do mikrokontrolera (inny niż port zasilacza). W trybie Demo dostępne jest wirtualne MCU.':
        "Serial port of the USB-UART converter connected to the microcontroller (not the supply's port). In Demo mode a virtual MCU is available.",
    'Prędkość':
        'Baud rate',
    'Prędkość UART ustawiona w firmware (Serial.begin).':
        'UART speed set in the firmware (Serial.begin).',
    'Połącz z MCU':
        'Connect MCU',
    'Wysyła HELLO – firmware odpowiada nazwą urządzenia i listą etapów, a potem czeka na komendy':
        'Sends HELLO – the firmware answers with its device name and stage list, then waits for commands',
    'Wysyła CYCLE – firmware wraca do zwykłego cyklu pracy (etapy + uśpienie). Statystyki liczą się z tego cyklu.':
        'Sends CYCLE – the firmware returns to its normal duty cycle (stages + sleep). Statistics are computed from this cycle.',
    'Nie połączono':
        'Not connected',
    'Test wybiórczy':
        'Selective test',
    'Pomiar bazowy':
        'Baseline',
    'Jak długo mierzyć prąd w spoczynku (komenda IDLE), zanim zostaną uruchomione etapy. To poziom odniesienia dla Δ.':
        'How long to measure the idle current (IDLE command) before the stages run. This is the reference for Δ.',
    'Czas na etap':
        'Time per stage',
    'Każdy etap jest wykonywany w pętli przez ten czas (komenda RUN). Krótkie operacje (np. odczyt I2C) potrzebują ≥ 2 s, by zasilacz zmierzył stały przyrost prądu.':
        'Each stage is run in a loop for this long (RUN command). Short operations (e.g. an I2C read) need ≥ 2 s for the supply to measure a steady current increase.',
    'Kalkulator baterii':
        'Battery calculator',
    'Pojemność baterii zasilającej układ.':
        'Capacity of the battery powering the circuit.',
    'Użyteczna część':
        'Usable fraction',
    'Jaka część pojemności jest realnie dostępna. Typowo 70–85 %.':
        'How much of the capacity is really available. Typically 70–85 %.',
    'Prąd uśpienia':
        'Sleep current',
    'Prąd w czasie, w którym nie trwa żaden etap. „zmierzony” – z okresów SLEEP zgłoszonych przez firmware. Wpisz wartość, jeśli jest rzędu µA (poniżej rozdzielczości zasilacza).':
        "Current while no stage is running. “measured” – from the SLEEP periods reported by the firmware. Enter a value if it is in the µA range (below the supply's resolution).",
    'Kolumnę „Na godzinę” w tabeli możesz edytować – ile razy na godzinę wykonuje się dany etap.':
        'You can edit the “Per hour” column in the table – how many times per hour each stage runs.',
    'Otwiera okno z wykresem zasilania na żywo: ● REC zbiera każdą czynność MCU (komendy, etapy, testy, znaczniki) na liście, a jej wyniki można nanieść na wykres':
        'Opens a window with a live supply chart: ● REC lists every MCU activity (commands, stages, tests, markers) and its results can be put on the chart',
    'Średni prąd całego układu według harmonogramu z kolumny „Na godzinę” i szacowany czas pracy na baterii':
        'Average current of the whole circuit for the schedule in the “Per hour” column and the estimated battery life',
    'Zaczyna nową sesję pomiarową od teraz':
        'Starts a new measurement session from now',
    'Zaznacza etapy kolorowymi obszarami na wykresie na żywo':
        'Marks the stages as coloured areas on the live chart',
    'Kopiuje tabelę i wynik baterii do schowka':
        'Copies the table and the battery result to the clipboard',
    'Zapisz tabelę etapów i listę zdarzeń z czasami':
        'Save the stage table and the list of events with timestamps',
    '⚡ Energia':
        '⚡ Energy',
    'Etapy cyklu pracy: czas, prąd, ładunek, udział i kalkulator baterii':
        'Duty-cycle stages: time, current, charge, share and battery calculator',
    'Usuwa historię wyników i zebrane dane':
        'Clears the result history and collected data',
    'Zapisz historię wyników razem z danymi':
        'Save the result history together with the data',
    '📋 Wyniki':
        '📋 Results',
    'Historia wykonanych komend i etapów: status, czas, koszt energii, dane':
        'History of executed commands and stages: status, time, energy cost, data',
    'Log z mikrokontrolera z czasem odbioru. Linie protokołu #DPS są wyróżnione.':
        'Log from the microcontroller with the time of reception. #DPS protocol lines are highlighted.',
    '⌨ Log':
        '⌨ Log',
    'Surowy log z UART mikrokontrolera':
        "Raw log from the microcontroller's UART",
    'Witam się z MCU…':
        'Saying hello to the MCU…',
    'Połączenie z MCU przerwane':
        'MCU connection lost',
    'zakończono':
        'finished',
    'Eksport CSV':
        'Export CSV',
    'pomiar bazowy':
        'baseline measurement',
    'Pomiar bazowy ({s} s)…':
        'Baseline ({s} s)…',
    'Podsumowanie skopiowane do schowka':
        'Summary copied to the clipboard',
    '👋 Przywitaj':
        '👋 Say hello',
    '↻ Tryb normalny':
        '↻ Normal mode',
    '▶ Test wybiórczy':
        '▶ Selective test',
    'Pomiar bazowy, a potem każdy etap osobno: ile prądu dokłada ponad spoczynek i ile ładunku zużywa jedno wykonanie':
        'Baseline first, then every stage on its own: how much current it adds above idle and how much charge one execution uses',
    'zmierzony':
        'measured',
    '📈 Nagrywanie czynności':
        '📈 Activity recording',
    'Etap':
        'Stage',
    'Nazwa i opis etapu przesłane przez firmware':
        'Stage name and description sent by the firmware',
    'Wyst.':
        'Count',
    'Liczba wykonań w sesji':
        'Number of executions in the session',
    'Średni czas jednego wykonania':
        'Average duration of one execution',
    'Prąd śr.':
        'Mean current',
    'Średni prąd całego układu w czasie etapu. ⚠ – etap krótszy niż ~250 ms, wynik przybliżony (zasilacz mierzy ~11 razy na sekundę)':
        'Mean current of the whole circuit during the stage. ⚠ – stage shorter than ~250 ms, approximate result (the supply measures ~11 times per second)',
    'Ładunek zużyty przez jedno wykonanie etapu (cały układ)':
        'Charge used by one execution of the stage (whole circuit)',
    'Δ vs baza':
        'Δ vs baseline',
    'O ile etap podnosi prąd ponad spoczynek – z testu wybiórczego':
        'How much the stage raises the current above idle – from the selective test',
    'Udział':
        'Share',
    'Jaka część całego ładunku w sesji przypada na ten etap':
        "Which part of the whole session's charge falls on this stage",
    'Na godzinę':
        'Per hour',
    'Ile razy na godzinę wykonuje się etap – zmierzone, możesz wpisać własną wartość do kalkulatora baterii':
        'How many times per hour the stage runs – measured; enter your own value for the battery calculator',
    'Wyzeruj statystyki':
        'Reset statistics',
    'Etapy na wykresie':
        'Stages on chart',
    'Kopiuj podsumowanie':
        'Copy summary',
    '▶ Etapy':
        '▶ Stages',
    'Uruchamianie pojedynczych etapów cyklu na żądanie, z parametrami':
        'Run single duty-cycle stages on demand, with parameters',
    'Firmware nie zgłosił etapów (#DPS STAGE …).':
        'The firmware reported no stages (#DPS STAGE …).',
    '🩺 Diagnostyka':
        '🩺 Diagnostics',
    'Testy podzespołów zgłoszone przez firmware (status OK / WARN / FAIL)':
        'Component tests reported by the firmware (status OK / WARN / FAIL)',
    'Firmware nie zgłosił komend diagnostycznych (#DPS CMD … diag …).':
        'The firmware reported no diagnostic commands (#DPS CMD … diag …).',
    '📏 Pomiary':
        '📏 Measurements',
    'Komendy zbierające dane i pomiary z układu':
        'Commands that collect data and measurements from the circuit',
    'Firmware nie zgłosił komend pomiarowych (#DPS CMD … data …).':
        'The firmware reported no measurement commands (#DPS CMD … data …).',
    '🔧 Serwis':
        '🔧 Service',
    'Komendy serwisowe: informacje o urządzeniu, liczniki, restart':
        'Service commands: device info, counters, restart',
    'Firmware nie zgłosił komend serwisowych (#DPS CMD … maint …).':
        'The firmware reported no service commands (#DPS CMD … maint …).',
    '▶ Uruchom wszystkie diagnostyki':
        '▶ Run all diagnostics',
    'Wykonuje po kolei wszystkie komendy diagnostyczne (N razy lub w pętli) i podsumowuje wynik':
        'Runs all diagnostic commands one after another (N times or in a loop) and sums up the result',
    '▶ Sekwencja etapów':
        '▶ Stage sequence',
    'Wykonuje po kolei wszystkie etapy z wpisanymi parametrami (N razy lub w pętli)':
        'Runs all stages one after another with the entered parameters (N times or in a loop)',
    'Wyczyść wyniki':
        'Clear results',
    '🧪 Demo – wirtualne MCU':
        '🧪 Demo – virtual MCU',
    'Rozłącz MCU':
        'Disconnect MCU',
    'Połączono: {d} · firmware {f}':
        'Connected: {d} · firmware {f}',
    'Brak MCU':
        'No MCU',
    'Połącz się z MCU i przywitaj – firmware musi przesłać listę komend.':
        'Connect to the MCU and say hello – the firmware has to send its command list.',
    'zatrzymywanie…':
        'stopping…',
    'w toku':
        'running',
    '≈ {h} h ({d} dni)':
        '≈ {h} h ({d} days)',
    'Średnio {i} · {life}':
        'Average {i} · {life}',
    'Sesja {s} · {n} wykonań etapów · średni prąd zmierzony {i}':
        'Session {s} · {n} stage executions · measured mean current {i}',
    'Połącz się z MCU i przywitaj – firmware musi przesłać listę etapów.':
        'Connect to the MCU and say hello – the firmware has to send its stage list.',
    'Wyjście wyłączone':
        'Output is off',
    'Włącz wyjście zasilacza, aby zasilić układ.':
        'Switch the supply output on to power the circuit.',
    'Etap {s}: {k}/{n}':
        'Stage {s}: {k}/{n}',
    'Przebieg zapisany: {p} – otwarty w Analizie':
        'Run saved: {p} – opened in Analysis',
    'Podsumowanie zużycia – {d}':
        'Energy summary – {d}',
    'Brak odpowiedzi na HELLO – czy firmware używa protokołu #DPS i prędkość się zgadza?':
        'No answer to HELLO – does the firmware use the #DPS protocol and does the baud rate match?',
    'przebieg {r}/{n}':
        'run {r}/{n}',
    'brak odpowiedzi w ciągu 20 s':
        'no answer within 20 s',
    '💤 Uśpienie':
        '💤 Sleep',
    'Okresy SLEEP zgłoszone przez firmware':
        'SLEEP periods reported by the firmware',
    '⋯ Poza etapami':
        '⋯ Outside stages',
    'Start, oczekiwanie i wszystko, czego firmware nie oznaczył':
        'Boot, waiting and everything the firmware did not mark',
    'reszta':
        'rest',
    'Etap {s}: brak odpowiedzi (MCU zrestartował się lub nie zna etapu)':
        'Stage {s}: no answer (the MCU restarted or does not know the stage)',
    '{n}× w pętli':
        '{n}× in a loop',
    'Wirtualne MCU wymaga zasilacza w trybie Demo.':
        'The virtual MCU needs the supply in Demo mode.',
    '{ok} OK · {warn} WARN · {fail} FAIL':
        '{ok} OK · {warn} WARN · {fail} FAIL',
    'DPS-150 mini':
        'DPS-150 mini',
    'Włącz / wyłącz wyjście':
        'Switch output on / off',
    'Zamknij mini-okno':
        'Close the mini window',
    'Przeciągnij, aby przesunąć. Podwójne kliknięcie przywraca główne okno.':
        'Drag to move. Double-click restores the main window.',
    'Zakres osi czasu – ile ostatnich sekund widać na wykresie':
        'Time axis range – how many recent seconds are visible',
    'Zatrzymuje przewijanie (dane nadal są zbierane). W pauzie można przybliżać kółkiem i przesuwać wykres myszą, a statystyki dotyczą widocznego fragmentu. Ctrl+P':
        'Stops scrolling (data is still collected). While paused you can zoom with the wheel and pan with the mouse, and the statistics cover the visible part. Ctrl+P',
    'Wstawia znacznik z opisem w bieżącej chwili (np. „podłączono moduł”). Znaczniki trafiają też do nagrywanego CSV. Ctrl+M':
        'Inserts a marker with a description at the current moment (e.g. “module connected”). Markers are also written to the recorded CSV. Ctrl+M',
    'Usuwa historię pomiarów i znaczniki z wykresu':
        'Clears the measurement history and markers from the chart',
    'Zapisuje każdą próbkę na bieżąco do pliku CSV (Ctrl+R)':
        'Writes every sample to a CSV file as it arrives (Ctrl+R)',
    'Zapisuje całą zebraną historię do pliku CSV':
        'Saves the whole collected history to a CSV file',
    'Zapisuje obraz wykresu':
        'Saves the chart as an image',
    'Ładunek i energia policzone w programie z próbek (całkowanie), niezależnie od licznika w zasilaczu':
        "Charge and energy computed by the app from the samples (integration), independent of the supply's counter",
    'Znacznik':
        'Marker',
    'Opis znacznika (opcjonalnie):':
        'Marker description (optional):',
    'Eksport historii':
        'Export history',
    'Zapisz wykres':
        'Save chart',
    'Pokaż/ukryj wykres napięcia':
        'Show/hide the voltage chart',
    'Pokaż/ukryj wykres prądu':
        'Show/hide the current chart',
    'Pokaż/ukryj wykres mocy':
        'Show/hide the power chart',
    '📍 Znacznik':
        '📍 Marker',
    '● Nagrywaj':
        '● Record',
    'min':
        'min',
    'max':
        'max',
    'średnia':
        'mean',
    'Średnia arytmetyczna próbek w zakresie':
        'Arithmetic mean of the samples in range',
    'ostatnia':
        'last',
    '▶ Wznów':
        '▶ Resume',
    'zakres: {s} s · {n} próbek ({r}/s) · całka PC: {ah} mAh · {wh} mWh':
        'range: {s} s · {n} samples ({r}/s) · PC integral: {ah} mAh · {wh} mWh',
    'Nagrywanie do pliku CSV':
        'Record to CSV file',
    '■ Stop zapisu':
        '■ Stop recording',
    'Profil urządzenia':
        'Device profile',
    'Nazwa widoczna na liście profili':
        'Name shown in the profile list',
    'Nastawa ograniczenia prądu':
        'Current limit set point',
    'Próg zabezpieczenia przepięciowego (bez zmian = nie zmieniaj ustawienia zasilacza)':
        'Over-voltage protection threshold (unchanged = keep the supply setting)',
    'Próg zabezpieczenia nadprądowego (bez zmian = nie zmieniaj ustawienia zasilacza)':
        'Over-current protection threshold (unchanged = keep the supply setting)',
    'Notatka':
        'Note',
    'Dowolny opis – pokazywany w podpowiedzi profilu':
        'Any description – shown in the profile tooltip',
    'Profile urządzeń':
        'Device profiles',
    'Zapisane zestawy ustawień dla konkretnych urządzeń (napięcie, prąd, OVP, OCP)':
        'Saved sets of settings for specific devices (voltage, current, OVP, OCP)',
    'Ustawia w zasilaczu wartości z wybranego profilu':
        'Applies the values of the selected profile to the supply',
    'Zapisz bieżące ustawienia jako profil, edytuj lub usuń':
        'Save the current settings as a profile, edit or delete',
    'Zapisz bieżące ustawienia jako nowy profil…':
        'Save current settings as a new profile…',
    'Edytuj wybrany profil…':
        'Edit selected profile…',
    'Usuń wybrany profil':
        'Delete selected profile',
    'bez zmian':
        'unchanged',
    'Zastosuj':
        'Apply',
    'Nowy profil':
        'New profile',
    'Smoke test':
        'Smoke test',
    'NIEZALICZONY: {w}':
        'FAILED: {w}',
    'Nagraj kilka cykli pracy urządzenia (np. wybudzenie → pomiar → wysyłka → uśpienie). Profiler podzieli przebieg na fazę aktywną i spoczynkową, policzy średni prąd i oszacuje czas pracy na baterii. Uwaga: zasilacz mierzy prąd z rozdzielczością ~1 mA, więc prąd uśpienia rzędu µA wpisz ręcznie.':
        'Record a few operating cycles of the device (e.g. wake up → measure → transmit → sleep). The profiler splits the trace into active and idle phases, computes the average current and estimates the battery life. Note: the supply measures current with ~1 mA resolution, so enter µA-level sleep currents manually.',
    'Nagranie':
        'Recording',
    'Czas nagrania':
        'Recording time',
    'Nagranie zatrzyma się samo po tym czasie. „ręcznie” – do kliknięcia Stop. Obejmij co najmniej kilka pełnych cykli pracy.':
        'Recording stops automatically after this time. “manual” – until you click Stop. Cover at least a few complete operating cycles.',
    'Zbiera próbki prądu z zasilacza (wyjście musi być włączone)':
        'Collects current samples from the supply (the output must be on)',
    'Analizuj ostatnie N sekund z wykresu na żywo (N = czas nagrania, a dla „ręcznie” – cały bufor)':
        'Analyse the last N seconds of the live chart (N = recording time, or the whole buffer for “manual”)',
    'Analiza':
        'Analysis',
    'Próg wyznaczany w połowie między typowym prądem spoczynku a aktywności':
        'Threshold placed halfway between the typical idle and active current',
    'Próg aktywności':
        'Activity threshold',
    'Prąd powyżej progu = faza aktywna, poniżej = spoczynek. Możesz też przeciągnąć przerywaną linię na wykresie.':
        'Current above the threshold = active phase, below = idle. You can also drag the dashed line on the chart.',
    'Bateria':
        'Battery',
    'Nominalna pojemność baterii zasilającej urządzenie.':
        'Nominal capacity of the battery powering the device.',
    'Jaka część pojemności jest realnie dostępna (napięcie odcięcia, temperatura, starzenie). Typowo 70–85 %.':
        'How much of the capacity is really available (cut-off voltage, temperature, ageing). Typically 70–85 %.',
    'Zastępuje zmierzony prąd fazy spoczynkowej. Podaj wartość z karty katalogowej lub z miernika µA – zasilacz nie zmierzy tak małych prądów.':
        'Replaces the measured idle-phase current. Use the datasheet value or a µA meter reading – the supply cannot measure such small currents.',
    'Kopiuje wyniki do schowka jako tekst':
        'Copies the results to the clipboard as text',
    'Zapisz nagrane próbki':
        'Save the recorded samples',
    'Szacowany czas pracy na baterii przy zmierzonym profilu':
        'Estimated battery life for the measured profile',
    'Nagrano {n} próbek':
        'Recorded {n} samples',
    'Pobrano {n} próbek z wykresu':
        'Took {n} samples from the chart',
    'Raport profilu zasilania DPS-150':
        'DPS-150 power profile report',
    'Czas nagrania: {s} s, próbek: {n}':
        'Recording time: {s} s, samples: {n}',
    'Bateria: {c} mAh × {u} % → {life}':
        'Battery: {c} mAh × {u} % → {life}',
    'Raport skopiowany do schowka':
        'Report copied to the clipboard',
    'Bezpieczne pierwsze uruchomienie nowej płytki: napięcie rośnie powoli od zera, a prąd jest stale kontrolowany. Przy zwarciu lub zbyt dużym poborze wyjście zostaje natychmiast wyłączone, zanim coś się przegrzeje.':
        'Safe first power-up of a new board: the voltage rises slowly from zero while the current is constantly checked. On a short circuit or excessive draw the output is switched off immediately, before anything overheats.',
    'Parametry testu':
        'Test parameters',
    'Po zaliczonym teście zasilanie pozostaje włączone, aby można było dalej pracować z płytką':
        'After a passed test the power stays on so you can keep working with the board',
    'Napięcie docelowe':
        'Target voltage',
    'Napięcie pracy płytki, do którego narasta zasilanie.':
        'Operating voltage of the board that the supply ramps up to.',
    'Czas narastania':
        'Ramp time',
    'Jak długo napięcie rośnie od 0 do wartości docelowej.':
        'How long the voltage rises from 0 to the target value.',
    'Liczba kroków':
        'Number of steps',
    'Na ile kroków podzielić narastanie – po każdym kroku sprawdzany jest prąd.':
        'How many steps the ramp is split into – the current is checked after each step.',
    'Limit prądu zasilacza':
        'Supply current limit',
    'Sprzętowe ograniczenie prądu ustawione w zasilaczu na czas testu (ostatnia linia obrony).':
        'Hardware current limit set in the supply for the test (the last line of defence).',
    'Próg przerwania':
        'Abort threshold',
    'Jeśli prąd przekroczy tę wartość, wyjście zostanie natychmiast wyłączone i test oznaczony jako nieudany.':
        'If the current exceeds this value, the output is switched off immediately and the test is marked as failed.',
    'Min. rezystancja':
        'Min. resistance',
    'Wykrywanie zwarcia: gdy U/I spadnie poniżej tej wartości (przy prądzie > 5 mA), obciążenie wygląda jak zwarcie.':
        'Short-circuit detection: when U/I falls below this value (at more than 5 mA), the load looks like a short.',
    'Czas obserwacji':
        'Observation time',
    'Ile sekund obserwować prąd po osiągnięciu napięcia docelowego.':
        'How many seconds to watch the current after reaching the target voltage.',
    'Oczekiwany prąd od':
        'Expected current from',
    'Dolna granica poprawnego poboru po narastaniu – mniejszy prąd może oznaczać brak zasilania części układu (— = nie sprawdzaj).':
        'Lower limit of correct consumption after the ramp – a lower current may mean part of the circuit is not powered (— = do not check).',
    'Oczekiwany prąd do':
        'Expected current to',
    'Górna granica poprawnego poboru (— = nie sprawdzaj).':
        'Upper limit of correct consumption (— = do not check).',
    'Po zaliczonym teście wyjście zostanie na chwilę wyłączone i włączone ponownie. Mikrokontrolery (np. ESP32) często nie startują przy powolnym narastaniu napięcia w czasie testu i zostają w resecie – szybkie włączenie zapewnia poprawny start.':
        'After a passed test the output is briefly switched off and on again. Microcontrollers (e.g. ESP32) often fail to start during the slow voltage ramp of the test and stay in reset – a fast power-up ensures a proper start.',
    'Test nie był jeszcze uruchamiany':
        'The test has not been run yet',
    'Test w toku…':
        'Test in progress…',
    'Prąd {i} mA przekroczył próg przerwania przy {u} V':
        'Current {i} mA exceeded the abort threshold at {u} V',
    'Rezystancja obciążenia {r} Ω < {m} Ω przy {u} V – możliwe zwarcie':
        'Load resistance {r} Ω < {m} Ω at {u} V – possible short circuit',
    'Zasilacz wszedł w ograniczenie prądu ({i} mA) przy {u} V':
        'The supply entered current limiting ({i} mA) at {u} V',
    'Zadziałało zabezpieczenie {p}':
        'Protection {p} tripped',
    'Start: 0 → {v} V w {t} s, limit {i} A':
        'Start: 0 → {v} V in {t} s, limit {i} A',
    'Średni pobór {i} mA przy {v} V':
        'Average draw {i} mA at {v} V',
    'ZALICZONY: {t}':
        'PASSED: {t}',
    'ręcznie':
        'manual',
    'Z wykresu':
        'From chart',
    'Automatyczny próg':
        'Automatic threshold',
    'Kopiuj raport':
        'Copy report',
    'próg':
        'threshold',
    'Nagrywanie… {n} próbek, zostało {s} s':
        'Recording… {n} samples, {s} s left',
    'Nagrywanie… {n} próbek':
        'Recording… {n} samples',
    'Wykres jest pusty':
        'The chart is empty',
    'Nie wykryto faz pracy i uśpienia – pobór jest stały (różnice to szum pomiaru).':
        'No active/sleep phases detected – the draw is constant (the differences are measurement noise).',
    '≈ {h} h  ({d} dni)':
        '≈ {h} h  ({d} days)',
    'wył.':
        'off',
    '—':
        '—',
    'Zostaw wyjście włączone po pozytywnym wyniku':
        'Keep the output on after a passed test',
    'Szybki restart zasilania po teście':
        'Fast power cycle after the test',
    '▶ Start testu':
        '▶ Start test',
    'Ustawia 0 V, włącza wyjście i powoli podnosi napięcie':
        'Sets 0 V, switches the output on and slowly raises the voltage',
    'próg przerwania':
        'abort threshold',
    'Osiągnięto {v} V – obserwacja przez {h} s':
        'Reached {v} V – observing for {h} s',
    'Test przerwany':
        'Test aborted',
    'Średni prąd':
        'Average current',
    'Średnia ważona czasem z całego nagrania':
        'Time-weighted average over the whole recording',
    'Średni prąd (z uśpieniem)':
        'Average current (with sleep)',
    'Średnia po podstawieniu ręcznego prądu uśpienia':
        'Average after substituting the manual sleep current',
    'Prąd szczytowy':
        'Peak current',
    'Średnia moc':
        'Average power',
    'Prąd w fazie aktywnej':
        'Current in active phase',
    'Prąd w spoczynku (zmierzony)':
        'Idle current (measured)',
    'Wypełnienie':
        'Duty cycle',
    'Jaki procent czasu urządzenie jest aktywne':
        'Percentage of time the device is active',
    'Cykle':
        'Cycles',
    'Liczba wykrytych faz aktywnych':
        'Number of detected active phases',
    'Okres cyklu':
        'Cycle period',
    'Średni czas między początkami kolejnych faz aktywnych':
        'Average time between the starts of consecutive active phases',
    'Długość fazy aktywnej':
        'Active phase length',
    'Ładunek na cykl':
        'Charge per cycle',
    'Ładunek / energia':
        'Charge / energy',
    'Narastanie: {u} V, {i} mA':
        'Ramping: {u} V, {i} mA',
    'Średni prąd {i} mA poniżej oczekiwanego {m} mA':
        'Average current {i} mA below the expected {m} mA',
    'Średni prąd {i} mA powyżej oczekiwanego {m} mA':
        'Average current {i} mA above the expected {m} mA',
    'Szybki restart zasilania (wyłączenie na {t} s)':
        'Fast power cycle (off for {t} s)',
    'ZALICZONY':
        'PASSED',
    'NIEZALICZONY':
        'FAILED',
    'Sekwencer':
        'Sequencer',
    'Krzywa I-U':
        'I-V curve',
    'Program to lista kroków wykonywanych po kolei: w każdym kroku zasilacz ustawia napięcie i prąd, trzyma je przez podany czas, a potem przechodzi do następnego.':
        'A program is a list of steps executed in order: in each step the supply sets the voltage and current, holds them for the given time and then moves to the next one.',
    'Napięcie ustawiane w tym kroku':
        'Voltage set in this step',
    'Ograniczenie prądu w tym kroku':
        'Current limit in this step',
    'Jak długo trzymać ten krok, w sekundach':
        'How long to hold this step, in seconds',
    'Czy wyjście ma być włączone w tym kroku (odznacz, aby zrobić przerwę bez napięcia)':
        'Whether the output is on in this step (untick for a pause without voltage)',
    'Kliknij dwukrotnie komórkę, aby ją edytować. Kolumna „Wyjście” to pole wyboru.':
        'Double-click a cell to edit it. The “Output” column is a checkbox.',
    'Generator programu':
        'Program generator',
    'Typ':
        'Type',
    'Rampa – wartość rośnie (lub maleje) o stały krok. Sinus – napięcie oscyluje między „Od” i „Do”. Prostokąt – przełączanie między „Od” i „Do”.':
        'Ramp – the value rises (or falls) by a fixed step. Sine – the voltage oscillates between “From” and “To”. Square – switching between “From” and “To”.',
    'Od':
        'From',
    'Wartość początkowa (V dla napięcia, A dla prądu)':
        'Start value (V for voltage, A for current)',
    'Do':
        'To',
    'Wartość końcowa':
        'End value',
    'Krok / próbek':
        'Step / samples',
    'Dla rampy: o ile zmienia się wartość w każdym kroku. Dla sinusa: liczba kroków na jeden okres (min. 4).':
        'For a ramp: how much the value changes per step. For a sine: number of steps per period (min. 4).',
    'Czas kroku':
        'Step time',
    'Czas trwania każdego wygenerowanego kroku':
        'Duration of each generated step',
    'Limit drugiej wielkości':
        'Limit of the other quantity',
    'Dla rampy/sinusa napięcia – ograniczenie prądu [A]. Dla rampy prądu – napięcie [V].':
        'For a voltage ramp/sine – current limit [A]. For a current ramp – voltage [V].',
    'Okresy':
        'Periods',
    'Ile okresów sinusa lub prostokąta wygenerować':
        'How many sine or square periods to generate',
    'Generuj do tabeli':
        'Generate into table',
    'Zastępuje zawartość tabeli wygenerowanym programem':
        'Replaces the table contents with the generated program',
    'Wykonanie':
        'Execution',
    'Powtórzenia':
        'Repetitions',
    'Ile razy wykonać cały program. 0 (∞) – bez końca, aż do Stop.':
        'How many times to run the whole program. 0 (∞) – endlessly, until Stop.',
    'Po zakończeniu lub przerwaniu programu wyjście zostanie wyłączone':
        'The output is switched off when the program ends or is aborted',
    'Zapisz program':
        'Save program',
    'Wczytaj program':
        'Load program',
    'Charakterystyka prądowo-napięciowa: zasilacz krok po kroku zmienia napięcie (lub prąd) i mierzy, jak reaguje podłączony element – np. dioda LED, żarówka, ogniwo.':
        'Current-voltage characteristic: the supply changes the voltage (or current) step by step and measures how the connected component responds – e.g. an LED, a bulb, a cell.',
    'Parametry przemiatania':
        'Sweep parameters',
    'Tryb':
        'Mode',
    'CV – zmieniane jest napięcie, prąd ograniczony limitem (diody, LED). CC – zmieniany jest prąd, napięcie ograniczone limitem.':
        'CV – the voltage is swept, current limited (diodes, LEDs). CC – the current is swept, voltage limited.',
    'Pierwsza wartość przemiatania':
        'First sweep value',
    'Ostatnia wartość przemiatania':
        'Last sweep value',
    'Krok':
        'Step',
    'Odstęp między punktami pomiarowymi. Mniejszy krok = dokładniejsza krzywa, dłuższy pomiar.':
        'Spacing between measurement points. Smaller step = more accurate curve, longer measurement.',
    'Limit':
        'Limit',
    'Zabezpieczenie badanego elementu: w trybie CV maksymalny prąd [A], w trybie CC maksymalne napięcie [V].':
        'Protects the component under test: in CV mode the maximum current [A], in CC mode the maximum voltage [V].',
    'Czas ustalania':
        'Settling time',
    'Czekanie po każdej zmianie, zanim zostanie wykonany pomiar (element musi się ustabilizować).':
        'Wait after each change before measuring (the component must settle).',
    'Uśrednianie':
        'Averaging',
    'Ile kolejnych pomiarów uśrednić w każdym punkcie – zmniejsza szum.':
        'How many consecutive readings to average at each point – reduces noise.',
    'Stop przy I >':
        'Stop if I >',
    'Przerwij, gdy zmierzony prąd przekroczy tę wartość (0 = wyłączone).':
        'Abort when the measured current exceeds this value (0 = disabled).',
    'Po pomiarze wyjście zostanie wyłączone':
        'The output is switched off after the measurement',
    'Poprzednie pomiary zostają na wykresie (cieńszą linią) – wygodne do porównywania elementów':
        'Previous measurements stay on the chart (thinner line) – handy for comparing components',
    'Przykład: dioda LED – tryb CV 0→3.2 V, krok 0.02 V, limit 0.02 A.':
        'Example: LED – CV mode 0→3.2 V, step 0.02 V, limit 0.02 A.',
    'Usuń wszystkie przebiegi z wykresu':
        'Remove all traces from the chart',
    'Zapisz punkty bieżącego przebiegu (U, I, R, P)':
        'Save the points of the current trace (U, I, R, P)',
    'Logarytmiczna oś prądu – lepiej widać zakres małych prądów':
        'Logarithmic current axis – small currents are easier to see',
    'Napięcie zmierzone':
        'Measured voltage',
    'Prąd zmierzony':
        'Measured current',
    'Eksport krzywej I-U':
        'Export I-V curve',
    'U [V]':
        'U [V]',
    'I [A]':
        'I [A]',
    'Wyjście':
        'Output',
    '+ Krok':
        '+ Step',
    'Dodaj krok na końcu programu':
        'Add a step at the end of the program',
    'Usuń zaznaczone kroki':
        'Remove the selected steps',
    'Przesuń zaznaczony krok w górę':
        'Move the selected step up',
    'Przesuń zaznaczony krok w dół':
        'Move the selected step down',
    'Usuń wszystkie kroki':
        'Remove all steps',
    'Wczytaj…':
        'Load…',
    'Wczytaj program z pliku JSON':
        'Load the program from a JSON file',
    'Zapisz…':
        'Save…',
    'Zapisz program do pliku JSON':
        'Save the program to a JSON file',
    'Rampa napięcia':
        'Voltage ramp',
    'Rampa prądu':
        'Current ramp',
    'Sinus napięcia':
        'Voltage sine',
    'Fala prostokątna U':
        'Square wave U',
    'Wyłącz wyjście na końcu':
        'Switch output off at the end',
    '▶ Start':
        '▶ Start',
    'Uruchamia program od pierwszego kroku':
        'Runs the program from the first step',
    'Za dużo kroków':
        'Too many steps',
    'Program przekracza 5000 kroków – zwiększ krok.':
        'The program exceeds 5000 steps – increase the step.',
    'Przemiatanie napięcia (CV)':
        'Voltage sweep (CV)',
    'Przemiatanie prądu (CC)':
        'Current sweep (CC)',
    'Zachowaj poprzednie przebiegi':
        'Keep previous traces',
    '▶ Pomiar':
        '▶ Measure',
    'Rozpoczyna przemiatanie i rysowanie krzywej':
        'Starts the sweep and draws the curve',
    'log I':
        'log I',
    'bieżący':
        'current',
    'Za dużo punktów':
        'Too many points',
    'Ponad 5000 punktów – zwiększ krok.':
        'More than 5000 points – increase the step.',
    'Imax = {i} mA   U(10% Imax) ≈ {u} V':
        'Imax = {i} mA   U(10% Imax) ≈ {u} V',
    'przebieg {n}':
        'trace {n}',
    '{k}/{n}  zadane {x} → {u} V, {i} mA':
        '{k}/{n}  set {x} → {u} V, {i} mA',
    'Zatrzymano: I ≥ {v} A':
        'Stopped: I ≥ {v} A',
    'Zatrzymano: zabezpieczenie {p}':
        'Stopped: protection {p}',
    'Niepoprawna wartość w wierszu {r}':
        'Invalid value in row {r}',
    'Pętla {l}/{L} · krok {k}/{n}: {v} V, {i} A, {t} s':
        'Loop {l}/{L} · step {k}/{n}: {v} V, {i} A, {t} s',
    'Włącza / wyłącza wyjście zasilacza.\nCtrl+Spacja – przełącz, Esc – natychmiast wyłącz.':
        'Switches the supply output on / off.\nCtrl+Space – toggle, Esc – switch off immediately.',
    'Wpisz wartość i naciśnij Enter albo przewiń kółkiem myszy – każdy ruch zmienia wartość o wybrany krok. Zmiana trafia do zasilacza po chwili bez ruchu.':
        'Type a value and press Enter, or scroll the mouse wheel – each notch changes the value by the selected step. The change is sent to the supply after a short pause.',
    'krok':
        'step',
    'Wielkość zmiany dla kółka myszy i przycisków − / +':
        'Change size for the mouse wheel and the − / + buttons',
    'Pamięć M{n} w zasilaczu.\nKlik – ustaw te wartości jako bieżące nastawy.\nPrawy przycisk – zapisz bieżące nastawy do M{n} lub edytuj.':
        'Memory M{n} in the supply.\nClick – use these values as the current set points.\nRight click – store the current set points to M{n} or edit.',
    'Podgląd konsoli pod wykresem – kliknij, aby rozwinąć / zwinąć':
        'Console preview under the chart – click to expand / collapse',
    'Log MCU':
        'MCU log',
    'Ramki zasilacza':
        'Supply frames',
    'Co pokazuje konsola: log z UART mikrokontrolera lub ramki protokołu zasilacza':
        "What the console shows: the microcontroller's UART log or the supply's protocol frames",
    '⚠  {p}  ·  WYŁĄCZONE':
        '⚠  {p}  ·  OFF',
    'max {m} {u}':
        'max {m} {u}',
    'Maksimum zgłaszane przez zasilacz (zależy od napięcia zasilania wejściowego)':
        'Maximum reported by the supply (depends on the input supply voltage)',
    'Kliknij, aby zwinąć / rozwinąć':
        'Click to collapse / expand',
    'Konsola':
        'Console',
    '⏻  WYJŚCIE  ON':
        '⏻  OUTPUT  ON',
    '⏻  WYJŚCIE  OFF':
        '⏻  OUTPUT  OFF',
    'Ładowanie wstępne':
        'Pre-charge',
    'CC – stały prąd':
        'CC – constant current',
    'CV – stałe napięcie':
        'CV – constant voltage',
    'Moduły ESP32, ESP8266, większość MCU 3.3 V':
        'ESP32, ESP8266 modules, most 3.3 V MCUs',
    'Arduino, Raspberry Pi Pico, urządzenia USB':
        'Arduino, Raspberry Pi Pico, USB devices',
    'Zamiast jednego ogniwa Li-ion':
        'Instead of a single Li-ion cell',
    'Taśmy LED, wentylatory, przekaźniki 12 V':
        'LED strips, fans, 12 V relays',
}
