*** Settings ***
Library    ./GstRtspServerLibrary.py
Library    Process

*** Variables ***
${RTSP_URL}         rtsp://localhost:8554/test
${MP4_PATH}         ${EMPTY}
${CLIENT_TIMEOUT}   NONE
*** Test Cases ***
Call GstRtspServerLibrary
    # Use the MP4_PATH variable from command line
    Run Keyword If    '${MP4_PATH}' == 'NONE' or '${MP4_PATH}' == '${EMPTY}'
    ...    Start RTSP Server    ${EMPTY}    /test
    ...    ELSE
    ...    Start RTSP Server    ${MP4_PATH}    /test

    # Give the server some time to start up
    Sleep   5s

    # Verify RTSP server is listening on port 8554
    Verify Port Is Listening    8554

    # Test stream connectivity
    #${gst_rtsp_client_cmd}=    Set Variable    gst-launch-1.0 rtspsrc location=${RTSP_URL} ! fakesink
    ${gst_rtsp_client_cmd}=    Set Variable    sh /opt/PSE1-customer-app/tspu_launch.sh

    Run Keyword If    '${MP4_PATH}' == 'NONE' or '${MP4_PATH}' == '${EMPTY}'
        # With a test source, the RTSP server is killed via SIGTERM after a timeout
    ...    Set Test Variable    ${CLIENT_TIMEOUT}    5s
    ...    ELSE
        # With a real MP4 source, the video will play and the server will then exit cleanly
    ...    Set Test Variable    ${CLIENT_TIMEOUT}    NONE

    ${rtsp_client_process}=    Run Process    /bin/bash    -c    ${gst_rtsp_client_cmd}    timeout=${CLIENT_TIMEOUT}
    Log    ${rtsp_client_process.stdout}
    Log    ${rtsp_client_process.stderr}

    # RTSP server killed by SIGTERM
    Verify RTSP Server Is Killed    ${rtsp_client_process.rc}
    Stop RTSP Server

*** Keywords ***
Verify Port Is Listening
    [Arguments]    ${port}
    ${result}=    Run Process    netstat    -tuln
    Log    ${result.stdout}
    Should Be Equal As Integers    ${result.rc}    0    msg=netstat command failed
    Should Contain    ${result.stdout}    :${port}    msg=Port ${port} is not in netstat output
    ${cmd}=    Set Variable    netstat -tuln | grep ':${port}.*LISTEN'
    ${grep_result}=    Run Process    /bin/bash    -c    ${cmd}
    Should Be Equal As Integers    ${grep_result.rc}    0    msg=Port ${port} is not in LISTEN state
    Log    Port ${port} is listening    level=INFO

Verify RTSP Server Is Killed
    [Arguments]     ${process_ret_val}
    Run Keyword If    '${MP4_PATH}' == 'NONE' or '${MP4_PATH}' == '${EMPTY}'
    # With a test source, the RTSP server is killed via SIGTERM
    ...    Should Be Equal As Integers    ${process_ret_val}    -15
    ...    ELSE
    # With a real MP4 source, the video will play and the server will then exit cleanly
    ...    Should Be Equal As Integers    ${process_ret_val}    0
