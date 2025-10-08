import gi

gi.require_version('Gst', '1.0')
gi.require_version('GstRtspServer', '1.0')
from gi.repository import Gst, GstRtspServer, GLib
import threading
import os
import argparse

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
            "! nvvideoconvert "
            "! video/x-raw(memory:NVMM),format=NV12 "
            "! nvv4l2h264enc control-rate=1 bitrate=500000 iframeinterval=30 preset-level=1 insert-sps-pps=true "
            "! h264parse "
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
        self._auto_stop_on_client_disconnection = True
    
    def _on_client_connected(self, _server, client):
        print("A client has connected! Set disconnect action")
        if self._auto_stop_on_client_disconnection:
            client.connect("closed", self._on_client_disconnected)
    
    def _on_client_disconnected(self, client):
        # Belt and braces - should never get here if this is not true
        if self._auto_stop_on_client_disconnection:
            print("A client has disconnected! Stopping server")
            GLib.idle_add(self.stop_rtsp_server)

    def start_rtsp_server(self, 
                          mp4_path=None, 
                          mount_point="/test", 
                          port=8554, 
                          host="localhost",
                          auto_stop_on_client_disconnection=True):
        """Start RTSP server

        Args:
            mp4_path: Path to MP4 file (uses test pattern if None/empty)
            mount_point: RTSP mount point (default: /test)
            port: Server port (default: 8554)
            host: IP address (default:localhost)
            auto_stop_on_client_disconnection: The server will auto stop when a client DCs
        """
        if self.server is not None:
            raise RuntimeError("RTSP server is already running")

        self.server = GstRtspServer.RTSPServer()
        self.server.set_address(str(host))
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

        print("\n" + "=" * 60)
        print("RTSP Server is running")
        print("=" * 60)
        print("\nTest with:")
        print(f"  ffplay rtsp://{host}:{port}{mount_point}")

        mounts = self.server.get_mount_points()
        mounts.add_factory(mount_point, factory)
        self.server.attach(None)

        # Set hooks for client connection and disconnection actions
        self._auto_stop_on_client_disconnection = auto_stop_on_client_disconnection
        self.server.connect("client-connected", self._on_client_connected)

        self.loop = GLib.MainLoop()
        self.thread = threading.Thread(target=self.loop.run, daemon=True)
        self.thread.start()
    
    def stop_rtsp_server(self):
        """Stop the RTSP server"""
        if self.loop is not None:
            self.loop.quit()
        
        this_thread = self.thread
        self.server = None
        self.loop = None
        self.thread = None

        if this_thread is not None and threading.current_thread() is not this_thread:
            this_thread.join(timeout=2)

        print("RTSP server stopped")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mp4", default=None, help="Path to the MP4 file")
    parser.add_argument("--mount", default="/test", help="RTSP mount point")
    parser.add_argument("--port", type=int, default=8554, help="RTSP server port")
    parser.add_argument("--host", default="localhost", help="RTSP server address")
    
    args = parser.parse_args()


    lib = GstRtspServerLibrary()
    lib.start_rtsp_server(mp4_path=args.mp4, mount_point=args.mount, port=args.port, host=args.host)

    print("\nPress Ctrl+Z to stop")
    print("=" * 60 + "\n")

    try:
        # Block until the RTSP GLib loop thread exits
        this_thread = lib.thread
        if this_thread is not None:
            this_thread.join()
    except KeyboardInterrupt:
        print("\nShutting down...")
        lib.stop_rtsp_server()

if __name__ == "__main__":
    main()