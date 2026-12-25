"""Windows DXGI adapter selection for ONNX Runtime DirectML."""
import ctypes as c
import uuid


class AdapterInfo(c.Structure):
    _fields_=[("name",c.c_wchar*128),("vendor",c.c_uint),("device",c.c_uint),
              ("subsys",c.c_uint),("revision",c.c_uint),("vram",c.c_size_t),
              ("system",c.c_size_t),("shared",c.c_size_t),("luid",c.c_uint*2),("flags",c.c_uint)]


def adapters():
    # IDXGIFactory1::EnumAdapters1 uses the DXGI order expected by DirectML.
    ptr=c.c_void_p
    def call(obj,slot,*types):
        vtable=c.cast(obj,c.POINTER(c.POINTER(ptr))).contents
        return c.WINFUNCTYPE(c.c_long,ptr,*types)(vtable[slot])
    factory=ptr()
    guid=c.create_string_buffer(uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le)
    if c.windll.dxgi.CreateDXGIFactory1(c.byref(guid),c.byref(factory))!=0:
        raise OSError("DXGI unavailable")
    found=[]
    try:
        for n in range(32):
            adapter=ptr()
            if call(factory,12,c.c_uint,c.POINTER(ptr))(factory,n,c.byref(adapter))!=0:
                break
            try:
                desc=AdapterInfo()
                if call(adapter,10,c.POINTER(AdapterInfo))(adapter,c.byref(desc))==0:
                    found.append((n,desc.vendor,desc.name))
            finally:
                call(adapter,2)(adapter)
    finally:
        call(factory,2)(factory)
    return found


def select(devices):
    for index,vendor,name in devices:
        if vendor==0x1002 and "890M" in name.upper():
            return index
    raise RuntimeError("No Radeon 890M found. Check your AMD drivers and hybrid graphics mode.")


def configure(loader, index):
    # Only Supertonic sessions get these flags. Other ONNX users stay on CPU.
    ort=loader.ort
    if "DmlExecutionProvider" not in ort.get_available_providers():
        raise RuntimeError("DirectML is unavailable")
    class Runtime:
        def __getattr__(self,name):
            return getattr(ort,name)
        def InferenceSession(self, path, sess_options, providers):
            sess_options.enable_mem_pattern=False
            sess_options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
            return ort.InferenceSession(path,sess_options=sess_options,providers=[
                ("DmlExecutionProvider",{"device_id":str(index)}),"CPUExecutionProvider"])
    loader.ort=Runtime()
    loader.DEFAULT_ONNX_PROVIDERS=["DmlExecutionProvider","CPUExecutionProvider"]
