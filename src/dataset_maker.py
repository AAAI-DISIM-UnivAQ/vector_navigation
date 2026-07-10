# -*- coding: utf-8 -*-
from __future__ import print_function
import csv
import os


# Function to create or update a CSV file
def dataset_update_maker(new_data, file_name):
    # Check if the file already exists
    headers = []
    
    # new_data should have 7 ema data from distances + 1 sector choice = ()
    # Angles are implicit from index (0-35, each representing 10 degrees)
    num_distances = len(new_data) - 1  # Exclude command
    
    for i in range(num_distances):
        headers.append(f'Ema_sensor{i}')
    headers.append('Command')
    
    # Check if the file exists and if it is empty
    file_exists = os.path.exists(file_name)

    # Open the file in append mode
    with open(file_name, mode="a") as file_csv:
        writer = csv.writer(file_csv)

        # If the file is empty, write the headers
        if not file_exists or os.stat(file_name).st_size == 0:
            writer.writerow(headers)

        # Write the new data row
        
        writer.writerow(new_data)



# Example DataFrame to be added
