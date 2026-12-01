"""
rayneo.py - TCL RayNeo Air 2 glasses over USB HID (no UE imports, Windows only)

    glasses = RayNeoGlasses()
    glasses.start()             # looks for them until they are plugged in
    glasses.unity_quaternion    # (x, y, z, w), None until there is one
    glasses.unreal_quaternion   # the same rotation in Unreal's axes
    glasses.stop()

Speaks the protocol XRSDK.dll spoke, with the HID functions Windows already
has (through ctypes), so nothing has to be installed. A thread reads the 500
reports a second; what it costs is about 10 us of Python each.

Reports from the glasses, as ReadFile returns them (report id first):
    0  report id    1  0x99    2  0x65: sensor data
    5  float[3] acceleration, m/s^2    17  float[3] angular velocity, deg/s
    41 uint32 time, 0.1 ms             45  float proximity
Reports to them: 0x01 0x66 <command> <argument>, padded with zeros.
"""

import ctypes
import math
import struct
import sys
import threading

from ar_glasses.coords import unity_to_unreal
from ar_glasses.fusion import HeadFusion

VENDOR_ID = 0x1BBB
PRODUCT_ID = 0xAF50
REPORT_SIZE = 65

CMD_SENSORS_ON = 0x01
CMD_LUMINANCE = 0x09
CMD_PROXIMITY_ON = 0x38

FROM_GLASSES, SENSOR_DATA = 0x99, 0x65
WORN_PROXIMITY = 10000.0
TICKS_PER_SECOND = 10000
RETRY_SECONDS = 1.0

_RAD = math.pi / 180.0
_VECTORS = struct.Struct('<6f')
_TIME_PROXIMITY = struct.Struct('<If')
_MIN_REPORT = 41 + _TIME_PROXIMITY.size


class SensorSample:
    """One sensor report: accel (m/s^2), gyro (rad/s), ticks, worn."""
    __slots__ = ('accel', 'gyro', 'ticks', 'worn')

    def __init__(self, accel, gyro, ticks, worn):
        self.accel, self.gyro = accel, gyro
        self.ticks, self.worn = ticks, worn


def parse_report(data):
    """SensorSample, or None for any other report."""
    if (len(data) < _MIN_REPORT or data[1] != FROM_GLASSES
            or data[2] != SENSOR_DATA):
        return None
    ax, ay, az, gx, gy, gz = _VECTORS.unpack_from(data, 5)
    ticks, proximity = _TIME_PROXIMITY.unpack_from(data, 41)
    # (a sum is nan or inf if any part of it is)
    if not math.isfinite(ax + ay + az + gx + gy + gz):
        return None
    return SensorSample((ax, ay, az), (gx * _RAD, gy * _RAD, gz * _RAD),
                        ticks, proximity > WORN_PROXIMITY)


def command(number, argument=0):
    return bytes((0x01, 0x66, number, argument))


class Tracker:
    """Reports in, rotation out; the part that needs no hardware."""

    def __init__(self):
        self.fusion = HeadFusion()
        self.restart()

    def restart(self):
        self.fusion.reset()
        self.unity_quaternion = None
        self.worn = False
        self._ticks = None
        self._time = 0.0

    def feed(self, data):
        s = parse_report(data)
        if s is None:
            return False
        if self._ticks is not None:      # the counter wraps after five days
            self._time += ((s.ticks - self._ticks) & 0xFFFFFFFF) / TICKS_PER_SECOND
        self._ticks = s.ticks
        self.fusion.update(s.gyro, s.accel, self._time)
        self.worn = s.worn
        if self.fusion.settled:
            self.unity_quaternion = self.fusion.unity_quaternion
        return True


class RayNeoGlasses:

    def __init__(self, find=None):
        self._find = find or find_devices
        self._tracker = Tracker()     # kept, so the gyro bias is
        self._thread = None
        self._stop = threading.Event()
        self.connected = False
        self.connections = 0          # goes up by one with each connection
        self.error = None             # why they can't be used, if known

    @property
    def unity_quaternion(self):
        return self._tracker.unity_quaternion

    @property
    def unreal_quaternion(self):
        q = self._tracker.unity_quaternion
        return None if q is None else unity_to_unreal(q)

    @property
    def worn(self):
        """The proximity sensor sees a head."""
        return self._tracker.worn

    @property
    def calibrated(self):
        """The gyro bias is known (they have been still for 3 s)."""
        return self._tracker.fusion.gyro_bias.measured

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop = threading.Event()
        self.error = None
        self._thread = threading.Thread(target=self._run, args=(self._stop,),
                                        daemon=True, name='ar-glasses')
        self._thread.start()

    def stop(self):
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join(2.0)

    def _run(self, stop):
        while not stop.is_set():
            try:
                self._session(stop)
            except Exception as e:     # unplugged, in use, ...: try again
                self.error = str(e)
            finally:
                self.connected = False
            stop.wait(RETRY_SECONDS)

    def _session(self, stop):
        path = next(iter(self._find()), None)
        if path is None:
            self.error = 'not plugged in'
            return
        device = HidDevice(path)
        try:
            self._tracker.restart()
            silent = None
            while not stop.is_set():
                if silent is None or silent >= 10:      # at first, or asleep
                    self._switch_on(device)
                    silent = 0
                data = device.read(200)
                if data is None:
                    silent += 1
                elif self._tracker.feed(data):
                    silent = 0
                    if not self.connected:
                        self.error = None
                        self.connections += 1
                        self.connected = True
        finally:
            device.close()

    @staticmethod
    def _switch_on(device):
        """The three commands XRSDK_Init sent."""
        device.write(command(CMD_SENSORS_ON, 0))
        device.write(command(CMD_LUMINANCE, 1))
        device.write(command(CMD_PROXIMITY_ON, 1))


# Windows HID

if sys.platform == 'win32':
    from ctypes import wintypes as wt

    # Own instances: argtypes set on ctypes.windll would be everybody's.
    _k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    _hid = ctypes.WinDLL('hid', use_last_error=True)
    _setup = ctypes.WinDLL('setupapi', use_last_error=True)

    class _Guid(ctypes.Structure):
        _fields_ = [('a', wt.DWORD), ('b', wt.WORD), ('c', wt.WORD),
                    ('d', ctypes.c_ubyte * 8)]

    class _InterfaceData(ctypes.Structure):
        _fields_ = [('size', wt.DWORD), ('guid', _Guid), ('flags', wt.DWORD),
                    ('reserved', ctypes.c_size_t)]

    class _Caps(ctypes.Structure):
        _fields_ = [('usage', wt.USHORT), ('usage_page', wt.USHORT),
                    ('input_size', wt.USHORT), ('output_size', wt.USHORT),
                    ('feature_size', wt.USHORT), ('reserved', wt.USHORT * 27)]

    class _Overlapped(ctypes.Structure):
        _fields_ = [('internal', ctypes.c_size_t),
                    ('internal_high', ctypes.c_size_t),
                    ('offset', wt.DWORD), ('offset_high', wt.DWORD),
                    ('event', wt.HANDLE)]

    def _declare(function, result, *args):
        function.restype, function.argtypes = result, args

    _P = ctypes.POINTER
    _declare(_hid.HidD_GetHidGuid, None, _P(_Guid))
    _declare(_hid.HidD_GetPreparsedData, wt.BOOLEAN, wt.HANDLE, _P(ctypes.c_void_p))
    _declare(_hid.HidD_FreePreparsedData, wt.BOOLEAN, ctypes.c_void_p)
    _declare(_hid.HidP_GetCaps, ctypes.c_long, ctypes.c_void_p, _P(_Caps))
    _declare(_hid.HidD_SetNumInputBuffers, wt.BOOLEAN, wt.HANDLE, wt.ULONG)
    _declare(_setup.SetupDiGetClassDevsW, wt.HANDLE, _P(_Guid), wt.LPCWSTR,
             wt.HWND, wt.DWORD)
    _declare(_setup.SetupDiEnumDeviceInterfaces, wt.BOOL, wt.HANDLE,
             ctypes.c_void_p, _P(_Guid), wt.DWORD, _P(_InterfaceData))
    _declare(_setup.SetupDiGetDeviceInterfaceDetailW, wt.BOOL, wt.HANDLE,
             _P(_InterfaceData), ctypes.c_void_p, wt.DWORD, _P(wt.DWORD),
             ctypes.c_void_p)
    _declare(_setup.SetupDiDestroyDeviceInfoList, wt.BOOL, wt.HANDLE)
    _declare(_k32.CreateFileW, wt.HANDLE, wt.LPCWSTR, wt.DWORD, wt.DWORD,
             ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE)
    _declare(_k32.ReadFile, wt.BOOL, wt.HANDLE, ctypes.c_void_p, wt.DWORD,
             ctypes.c_void_p, _P(_Overlapped))
    _declare(_k32.WriteFile, wt.BOOL, wt.HANDLE, ctypes.c_void_p, wt.DWORD,
             ctypes.c_void_p, _P(_Overlapped))
    _declare(_k32.GetOverlappedResult, wt.BOOL, wt.HANDLE, _P(_Overlapped),
             _P(wt.DWORD), wt.BOOL)
    _declare(_k32.CancelIoEx, wt.BOOL, wt.HANDLE, _P(_Overlapped))
    _declare(_k32.CreateEventW, wt.HANDLE, ctypes.c_void_p, wt.BOOL, wt.BOOL,
             wt.LPCWSTR)
    _declare(_k32.ResetEvent, wt.BOOL, wt.HANDLE)
    _declare(_k32.WaitForSingleObject, wt.DWORD, wt.HANDLE, wt.DWORD)
    _declare(_k32.CloseHandle, wt.BOOL, wt.HANDLE)

    _INVALID = ctypes.c_void_p(-1).value
    _PRESENT_INTERFACES = 0x02 | 0x10
    _READ_WRITE, _SHARE, _OPEN_EXISTING = 0xC0000000, 0x3, 3
    _OVERLAPPED = 0x40000000
    _IO_PENDING, _WAIT_OBJECT = 997, 0

    def hid_paths():
        """Device paths of everything HID that is plugged in."""
        guid = _Guid()
        _hid.HidD_GetHidGuid(guid)
        devices = _setup.SetupDiGetClassDevsW(guid, None, None, _PRESENT_INTERFACES)
        if devices in (None, _INVALID):
            return []
        paths = []
        try:
            data = _InterfaceData()
            data.size = ctypes.sizeof(data)
            i = 0
            while _setup.SetupDiEnumDeviceInterfaces(devices, None, guid, i, data):
                i += 1
                size = wt.DWORD()
                _setup.SetupDiGetDeviceInterfaceDetailW(
                    devices, data, None, 0, size, None)
                if not size.value:
                    continue
                buffer = ctypes.create_string_buffer(size.value + 2)
                # cbSize counts the fixed part only, as the C compiler pads it.
                fixed = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
                struct.pack_into('<I', buffer, 0, fixed)
                if _setup.SetupDiGetDeviceInterfaceDetailW(
                        devices, data, buffer, size, None, None):
                    paths.append(ctypes.wstring_at(ctypes.addressof(buffer) + 4))
        finally:
            _setup.SetupDiDestroyDeviceInfoList(devices)
        return paths

    class HidDevice:
        """An open HID device; used by one thread."""

        def __init__(self, path):
            self._handle = _k32.CreateFileW(path, _READ_WRITE, _SHARE, None,
                                            _OPEN_EXISTING, _OVERLAPPED, None)
            if self._handle in (None, _INVALID):
                self._handle = None
                raise ctypes.WinError(ctypes.get_last_error())
            self._pending = False
            self._read_op, self._write_op = _Overlapped(), _Overlapped()
            for op in (self._read_op, self._write_op):
                op.event = _k32.CreateEventW(None, True, False, None)
            self._input_size, self._output_size = self._sizes()
            self._buffer = ctypes.create_string_buffer(self._input_size)
            # Holds half a second of reports, for when this thread is kept
            # waiting (the default is 32 reports, 64 ms).
            _hid.HidD_SetNumInputBuffers(self._handle, 256)

        def _sizes(self):
            parsed, caps = ctypes.c_void_p(), _Caps()
            if not _hid.HidD_GetPreparsedData(self._handle, parsed):
                return REPORT_SIZE, REPORT_SIZE
            try:
                _hid.HidP_GetCaps(parsed, caps)
            finally:
                _hid.HidD_FreePreparsedData(parsed)
            return caps.input_size or REPORT_SIZE, caps.output_size or REPORT_SIZE

        def read(self, timeout_ms):
            """One report, or None if none came. OSError when unplugged."""
            op = self._read_op
            if not self._pending:
                _k32.ResetEvent(op.event)
                if not _k32.ReadFile(self._handle, self._buffer,
                                     self._input_size, None, op):
                    self._check_pending()
                self._pending = True
            if _k32.WaitForSingleObject(op.event, timeout_ms) != _WAIT_OBJECT:
                return None
            self._pending = False
            return self._buffer.raw[:self._result(op)]

        def write(self, report):
            data = report.ljust(self._output_size, b'\0')
            op = self._write_op
            _k32.ResetEvent(op.event)
            if not _k32.WriteFile(self._handle, data, len(data), None, op):
                self._check_pending()
            if _k32.WaitForSingleObject(op.event, 1000) != _WAIT_OBJECT:
                self._cancel(op)
                raise OSError('the glasses do not answer')
            self._result(op)

        @staticmethod
        def _check_pending():
            error = ctypes.get_last_error()
            if error != _IO_PENDING:
                raise ctypes.WinError(error)

        def _result(self, op, wait=False):
            n = wt.DWORD()
            if not _k32.GetOverlappedResult(self._handle, op, n, wait):
                raise ctypes.WinError(ctypes.get_last_error())
            return n.value

        def _cancel(self, op):
            """Windows writes to the buffers until this is done."""
            _k32.CancelIoEx(self._handle, op)
            try:
                self._result(op, wait=True)
            except OSError:
                pass

        def close(self):
            if self._handle is None:
                return
            if self._pending:
                self._cancel(self._read_op)
                self._pending = False
            _k32.CloseHandle(self._handle)
            self._handle = None
            for op in (self._read_op, self._write_op):
                _k32.CloseHandle(op.event)

else:
    def hid_paths():
        return []

    class HidDevice:
        def __init__(self, path):
            raise OSError('AR glasses are only supported on Windows')


def find_devices():
    """Device paths of the glasses' sensor interface (number 0)."""
    wanted = 'vid_%04x&pid_%04x' % (VENDOR_ID, PRODUCT_ID)
    return [p for p in hid_paths()
            if wanted in p.lower() and ('&mi_' not in p.lower()
                                        or '&mi_0' in p.lower())]


if __name__ == '__main__':
    # cd Content/Scripts; python -m ar_glasses.rayneo
    import time
    g = RayNeoGlasses()
    g.start()
    try:
        while True:
            q = g.unity_quaternion
            if not g.connected or q is None:
                print('waiting for the glasses:', g.error)
            else:
                print('unity', ['%+.3f' % c for c in q],
                      'unreal', ['%+.3f' % c for c in g.unreal_quaternion],
                      'worn' if g.worn else '',
                      'calibrated' if g.calibrated else '')
            time.sleep(0.5)
    except KeyboardInterrupt:
        g.stop()
