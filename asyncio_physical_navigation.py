import asyncio
from src.physical.redis_body import PhysicalBody
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import event, Create3
from src.Redis_controller import RedisController

# Inizializzazione del robot via BLE
robot = Create3(Bluetooth())

async def run_controller_loop(controller):
    """Wrapper per eseguire il loop del controller sincrono su un thread dedicato."""
    while not controller.should_exit():
        # Esegue una singola iterazione bloccante KNN/Redis su un thread separato
        await asyncio.to_thread(controller.obstacle_avoidance)
        # Yields il controllo all'event loop
        await asyncio.sleep(0.001)

@event(robot.when_play)
async def robot_play(robot):
    print("[MAIN] Robot connesso via BLE!")
    body = PhysicalBody(robot)
    
    # 1. Istanziazione corretta della classe Controller
    controller = RedisController(auto_navigation=True)
    
    # Inizializza i canali Pub/Sub Redis
    await body.init_redis()
    print("[MAIN] Avvio dei Task daemon e del Controller KNN...")

    try:
        # 2. Tutti e 3 i task (Sensori, Comandi e Controller KNN) girano in parallelo
        await asyncio.gather(
            body.send_sensors_data(),
            body.get_cmd(),
            run_controller_loop(controller)
        )
    except (asyncio.CancelledError, KeyboardInterrupt):
        print("\n[MAIN] Task annullati da interruzione utente...")
    finally:
        print("[MAIN] Chiusura connessione e arresto motori...")
        await body.stop()

if __name__ == "__main__":
    # Avvia il loop dell'SDK iRobot
    robot.play()