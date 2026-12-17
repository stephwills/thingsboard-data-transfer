# Thingsboard data transfer

This is a Python script to download data from a Thingsboard device and upload it to another device using the API.

The script should be used with caution! It will check whether the time ranges overlap between the data you've downloaded and the existing data for the target device, which should raise an error. However, you should still be careful when writing data to ThingsBoard and ensure you have the correct device IDs set etc. 

You can test the code by trying to write to a test device and commenting out the upload to see the downloaded data.

*Note: this was put together quite quickly and will undergo some refining*

### Usage

- Install `requests`
- Change the settings at the top of the script (username, device IDs, key map etc.)
- The `TB_PASSWORD` is read from an environment variable
- Run the python script (you can comment out `upload_data(data, headers)` if you just want to see the downloaded data first)

Right now, the data limit is set to 100,000 data points (with no pagination set up). Doing this for very large datasets will require some modification to the script.