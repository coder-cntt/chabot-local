
import platform
import paddle
import paddleocr

print("===== ENVIRONMENT =====")
print("Python architecture:", platform.architecture()[0])
print("Machine:", platform.machine())

print("\n===== PADDLEPADDLE =====")
print("Version:", paddle.__version__)
print("Device:", paddle.device.get_device())

print("\n===== PADDLEOCR =====")
print("Version:", paddleocr.__version__)

print("\nInstallation check completed.")
