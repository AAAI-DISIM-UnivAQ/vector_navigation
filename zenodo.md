# vectors_store.csv

## Descrizione del file

Il file `vectors_store.csv` contiene il dataset finale impiegato per la rappresentazione vettoriale dello stato del robot e per la ricerca di similarità tramite coseno.  
Ogni riga del file corrisponde a un campione elaborato a partire dalle sessioni di esplorazione simulata e descrive una configurazione percettiva del robot associata a un determinato comando di navigazione.

Il dataset è composto da:
- 7 colonne relative ai dati sensoriali, utilizzate come embedding dello stato del robot;
- 1 colonna finale, `Command`, che identifica il comando associato al campione.

Le colonne presenti nel file sono:
- `Ema_sensor0`
- `Ema_sensor1`
- `Ema_sensor2`
- `Ema_sensor3`
- `Ema_sensor4`
- `Ema_sensor5`
- `Ema_sensor6`
- `Command`

Il file non contiene quindi misure grezze direttamente acquisite dai sensori, ma una rappresentazione già elaborata delle percezioni del robot.  
In particolare, i valori sono stati ottenuti dopo una fase di pre-processing volta a rendere i dati più regolari, meno rumorosi e più adatti all’uso in una pipeline di navigazione autonoma basata su Redis Vector Store e ricerca KNN con metrica di similarità del coseno.

## Significato delle colonne sensoriali

Le colonne `Ema_sensor0`–`Ema_sensor6` rappresentano la descrizione numerica dello stato percettivo del robot in un preciso istante o in un preciso segmento di esplorazione.  
Il prefisso `Ema` indica che i valori non sono stati mantenuti nella loro forma istantanea originale, ma sono stati filtrati e stabilizzati mediante operazioni di smoothing, così da ridurre le variazioni repentine dovute a rumore o micro-oscillazioni del comportamento.

Questa scelta è particolarmente importante perché, in un sistema di navigazione autonoma, stati percettivi molto simili devono essere riconosciuti come equivalenti anche quando i valori dei singoli sensori presentano piccole variazioni.  
L’obiettivo non è quindi memorizzare il dato puro, ma costruire una rappresentazione più robusta e semanticamente utile per il recupero del comando corretto.

## Metodologia di acquisizione

I dati sono stati raccolti attraverso più scenari di esplorazione simulata, progettati per coprire condizioni ambientali differenti e livelli crescenti di complessità.  
Le scene comprendono ambienti vuoti, un ufficio con ostacoli, le configurazioni del laboratorio ISR del 2025 e del 2026, un living room e un labirinto generato casualmente.

Questa varietà di scenari ha permesso di costruire un dataset più bilanciato e rappresentativo, capace di includere:
- ambienti semplici e regolari;
- configurazioni con ostacoli distribuiti in modo non uniforme;
- passaggi stretti e aree congestionate;
- situazioni critiche in cui il robot tende a rallentare, oscillare o andare in stallo.

Durante l’esplorazione, il robot ha seguito un algoritmo greedy di navigazione autonoma, supportato da Redis per la memorizzazione dei dati e per la selezione dei comandi.  
La parte esplorativa è stata essenziale perché ha permesso di registrare traiettorie molto diverse tra loro, contribuendo ad arricchire il dataset con forme percettive più varie e realistiche.

Nel caso del labirinto, ad esempio, è stato necessario intervenire sui parametri comportamentali per ridurre le oscillazioni e rendere il robot più stabile, senza compromettere la sua capacità di avanzare e di esplorare l’ambiente.  
Questo tipo di scenari ha fornito dati particolarmente utili per il successivo affinamento del modello basato su similarità vettoriale.

## Criterio di costruzione del dataset

La costruzione del `vectors_store` non avviene a partire da singole misure isolate, ma da segmenti di comportamento.  
In particolare, sono state considerate tutte le righe comprese tra due comandi consecutivi di avanzamento.

All’interno di ciascun segmento:
- i valori delle colonne sensoriali sono stati aggregati mediante media;
- il segmento è stato quindi sintetizzato in un singolo vettore rappresentativo;
- come comando associato è stato scelto il penultimo comando di avanzamento precedente al secondo comando `vai avanti`.

Questo criterio è stato adottato per trasformare una sequenza di campioni molto densa in rappresentazioni più compatte e meno sensibili al rumore.  
Invece di memorizzare ogni micro-variazione del comportamento, il dataset conserva una descrizione media del tratto percorso, che risulta più stabile e più utile per la fase di confronto vettoriale.

La scelta del penultimo comando di avanzamento come etichetta del segmento riflette inoltre il punto più significativo del tratto stesso, cioè il momento immediatamente precedente al nuovo ciclo di avanzamento.  
In questo modo il dataset associa a ciascun vettore una decisione coerente con la dinamica effettiva del robot.

Questa strategia ha permesso di:
- ridurre le oscillazioni nei tratti di navigazione;
- eliminare parte del rumore introdotto da variazioni troppo rapide;
- ottenere dati più consistenti e regolari;
- migliorare la qualità della ricerca per similarità coseno;
- rendere il dataset più robusto e affidabile per l’uso con Redis Vector Store.

## Utilizzo nel progetto

Il file `vectors_store.csv` costituisce la base per l’intera fase di indicizzazione e ricerca vettoriale del sistema.  
I dati contenuti nel file vengono caricati in Redis, dove vengono utilizzati per costruire l’indice vettoriale e per eseguire query KNN sullo spazio degli embedding.

In fase operativa, il sistema confronta il vettore sensoriale corrente con quelli memorizzati nel dataset e recupera il comando più simile tramite similarità del coseno.  
Questo consente di associare in tempo reale uno stato percettivo a una decisione di navigazione già osservata durante l’esplorazione.

Il file ha quindi una duplice funzione:
- da un lato rappresenta la base conoscitiva del sistema;
- dall’altro permette di collegare l’esperienza acquisita in simulazione con il comportamento decisionale del robot.

## Ruolo nel sistema

In sintesi, `vectors_store.csv` rappresenta il collegamento tra la fase di esplorazione e la fase decisionale del sistema.  
La sua struttura consente di associare in modo efficiente gli stati sensoriali ai comandi, fornendo una memoria vettoriale stabile, compatta e facilmente interrogabile.

Grazie a questa organizzazione, il sistema può sfruttare Redis Vector Store non solo come archivio di embedding, ma come componente attivo della navigazione autonoma, capace di supportare il recupero rapido del comando più adatto in base alla configurazione osservata dal robot.