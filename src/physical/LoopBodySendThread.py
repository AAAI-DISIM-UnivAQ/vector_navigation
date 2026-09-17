import threading
class LoopBodySendThread(threading.Thread):
    
    def __init__(self,sensors_data_method:None):
        super().__init__()
        self._sensors_data_method = sensors_data_method
        self._running = True
        
        
    def run(self):
        print("body send")
        
        while self._running and self._sensors_data_method :
            self._sensors_data_method()
    
    def stop(self):
        self._running = False    