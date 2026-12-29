import torch
import torch.nn as nn
import torchvision
import torch.backends.cudnn as cudnn
import torch.optim
import os
import sys
import argparse
import time
import dataloader
import model
import numpy as np
from torchvision import transforms
from PIL import Image
import glob
import time


 
def lowlight(image_path):
	data_lowlight = Image.open(image_path)

 

	data_lowlight = (np.asarray(data_lowlight)/255.0)



	# Automatically select GPU if available, otherwise CPU
	device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

	data_lowlight = torch.from_numpy(data_lowlight).float()
	data_lowlight = data_lowlight.permute(2, 0, 1)
	data_lowlight = data_lowlight.unsqueeze(0).to(device)

	DCE_net = model.enhance_net_nopool().to(device)

	# Load the trained model
	DCE_net.load_state_dict(
		torch.load(
			'snapshots/Epoch99.pth',
			map_location=device,
			weights_only=True
		)
	)

	DCE_net.eval()

	start = time.time()
	_,enhanced_image,_ = DCE_net(data_lowlight)

	end_time = (time.time() - start)
	print(end_time)
	
	# Change the output directory from test_data to result
	result_path = image_path.replace('test_data', 'result')

	# Automatically create the required folders (including subfolders)
	os.makedirs(os.path.dirname(result_path), exist_ok=True)

	# Save the enhanced image
	torchvision.utils.save_image(enhanced_image, result_path)

	print("Enhanced image saved:", result_path)



if __name__ == '__main__':
# test_images
	with torch.no_grad():
		filePath = 'data/test_data/'
	
		file_list = os.listdir(filePath)

		for file_name in file_list:
			test_list = glob.glob(filePath+file_name+"/*") 
			for image in test_list:
				# image = image
				print(image)
				lowlight(image)

		

