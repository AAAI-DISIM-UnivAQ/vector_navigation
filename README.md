# vector_navigation
visualizzatore come con il pepper 

Vector Space Mobile Robot Navigation in 2D spaces

n=7#numero di sensori 
Auto encoder:
input 4200 = n * 10 * 60 neuroni = 60 secondi di campionamento a 10Hz di 7 sensori di prossimità
Layer1:10n
hidden layer: obiettivo deve essere 14=2n neuroni
Layer2 = Layer1 = 10n
output 4200
total param = 4200 * 70 * 14 * 2 = 8.2M


1.costruire dataset per il machine learning dell'auto encoder :
 1.1)prevedere ambienti coppelia con nevigazione gredy :
    - vuoto 
    -my_home
    -isrlab2026
    -isrlab2025
    -office
    -labirinto
2.programmare in pythorch un autoencoder con caratteristiche mensionate in alto,salvare modello su file esterno     

3.estrazione encoder su file separato 

foto diagrammi mandati dal prof 

4.costruire vector space sugli ambienti coppelisa del passo 1 in redis utilizzando uscite encoder(latentspace)
  4.1 dato Xg il vettore dei dati grezzi ,Ye = Re(Xg) uscita encoder , Xema = Xg(n) ultimo campione C = gredy di Xema  nel vectore store salviamo Ye con C, V = (Ye ,C)

in questo modo l'encoder rappresenta un modulo percettivo e il vector store il controllo motorio 