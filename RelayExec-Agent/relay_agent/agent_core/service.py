"""WinSW 服务包装配置生成。"""


def winsw_xml(service_id: str, python_exe: str, script_path: str, workdir: str, log_dir: str) -> str:
    return f"""<service>
  <id>{service_id}</id>
  <name>{service_id}</name>
  <description>RelayExec Agent Core Service</description>
  <executable>{python_exe}</executable>
  <arguments>"{script_path}"</arguments>
  <workingdirectory>{workdir}</workingdirectory>
  <logpath>{log_dir}</logpath>
  <logmode>rotate</logmode>
  <startmode>Automatic</startmode>
  <onfailure action="restart" delay="10 sec"/>
</service>
"""
