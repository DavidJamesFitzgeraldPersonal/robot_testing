import gi

gi.require_version('Gst', '1.0')
gi.require_version('GstRtspServer', '1.0')
from gi.repository import Gst, GstRtspServer, GLib
import threading
import os

# Initialize GStreamer
Gst.init(None)
os.environ['GST_DEBUG'] = '1'

class Mp4RTSPMediaFactory(GstRtspServer.RTSPMediaFactory):
    """Simple RTSP Media Factory for MP4 files"""

    def __init__(self, mp4_path):
        print(f"Creating MP4 factory for: {mp4_path}")
        super().__init__()
        self.mp4_path = mp4_path
        self.set_shared(True)

    def do_create_element(self, url):
        print(f"Creating pipeline for: {self.mp4_path}")

        # Simple pipeline: filesrc reads the file, decodebin auto-decodes,
        # x264enc re-encodes to H264, rtph264pay packetizes for RTSP
        pipeline_str = (
            f"( filesrc location={self.mp4_path} "
            "! qtdemux name=demux demux. "
            "! queue "
            "! h264parse "
            "! rtph264pay name=pay0 pt=96 config-interval=1 )"
        )

        print(f"Pipeline: {pipeline_str}")
        try:
            return Gst.parse_launch(pipeline_str)
        except Exception as e:
            print(f"Failed to create pipeline: {e}")
            return None

class TestVideoRTSPMediaFactory(GstRtspServer.RTSPMediaFactory):
    """Simple test pattern factory"""

    def __init__(self):
        print(f"Creating Test Video factory")
        super().__init__()
        self.set_shared(True)

    def do_create_element(self, url):
        print("Creating test video pipeline")

        pipeline_str = (
            "( videotestsrc is-live=true "
            "! video/x-raw,width=640,height=480,framerate=30/1 "
            "! x264enc tune=zerolatency bitrate=500 speed-preset=superfast "
            "! rtph264pay name=pay0 pt=96 config-interval=1 )"
        )
        print(f"Pipeline: {pipeline_str}")
        return Gst.parse_launch(pipeline_str)

class GstRtspServerLibrary:
    """Robot Framework library for RTSP server"""

    ROBOT_LIBRARY_SCOPE = 'GLOBAL'

    def __init__(self):
        self.server = None
        self.loop = None
        self.thread = None

    def start_rtsp_server(self, mp4_path=None, mount_point="/test", port=8554):
        """Start RTSP server

        Args:
            mp4_path: Path to MP4 file (uses test pattern if None/empty)
            mount_point: RTSP mount point (default: /test)
            port: Server port (default: 8554)
        """
        if self.server is not None:
            raise RuntimeError("RTSP server is already running")

        self.server = GstRtspServer.RTSPServer()
        self.server.set_service(str(port))

        # Choose factory based on input
        if mp4_path is None or mp4_path == "":
            print("Using test video pattern")
            factory = TestVideoRTSPMediaFactory()
        else:
            if not os.path.exists(mp4_path):
                raise FileNotFoundError(f"MP4 file not found: {mp4_path}")
            print(f"Using MP4 file: {mp4_path}")
            factory = Mp4RTSPMediaFactory(mp4_path)

        mounts = self.server.get_mount_points()
        mounts.add_factory(mount_point, factory)
        self.server.attach(None)

        self.loop = GLib.MainLoop()
        self.thread = threading.Thread(target=self.loop.run, daemon=True)
        self.thread.start()

        print(f"RTSP server started at rtsp://localhost:{port}{mount_point}")

    def stop_rtsp_server(self):
        """Stop the RTSP server"""
        if self.loop is not None:
            self.loop.quit()
            if self.thread is not None:
                self.thread.join(timeout=2)

        self.server = None
        self.loop = None
        self.thread = None
        print("RTSP server stopped")

def main():
    """Standalone mode"""
    lib = GstRtspServerLibrary()
    lib.start_rtsp_server()

    print("\n" + "=" * 60)
    print("RTSP Server is running")
    print("=" * 60)
    print("\nTest with:")
    print("  ffplay rtsp://localhost:8554/test")
    print("\nPress Ctrl+C to stop")
    print("=" * 60 + "\n")

    try:
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down...")
        lib.stop_rtsp_server()

if __name__ == "__main__":
    main()