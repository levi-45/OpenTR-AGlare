import os

from enigma import iServiceInformation

from Components.Converter.Converter import Converter
from Components.Element import ElementError, cached


class AglareServiceTime(Converter):
	"""Cross-image ServiceTime converter (StartTime, EndTime, Duration)."""

	STARTTIME = 0
	ENDTIME = 1
	DURATION = 2

	def __init__(self, token):
		Converter.__init__(self, token)
		key = str(token or "").strip() if isinstance(token, str) else token
		self.type = {
			"Duration": self.DURATION,
			"EndTime": self.ENDTIME,
			"StartTime": self.STARTTIME,
		}.get(key)
		if self.type is None:
			raise ElementError("'%s' is not <StartTime|EndTime|Duration> for AglareServiceTime converter" % (token,))

	@cached
	def getTime(self):
		service = self.source.service
		info = self.source.info
		if not info or not service:
			return None

		if self.type == self.DURATION:
			duration = info.getLength(service)
			if duration == -1:
				try:
					event = info.getEvent(service)
					if event:
						duration = event.getDuration()
				except Exception:
					pass
			return duration if duration is not None and duration >= 0 else None

		if self.type == self.STARTTIME:
			begin = info.getInfo(service, iServiceInformation.sTimeCreate)
			if begin == -1:
				try:
					service_path = service.getPath()
					if service_path and os.path.exists(service_path):
						return int(os.lstat(service_path).st_mtime)
				except Exception:
					pass
				return None
			return begin if begin and begin > 0 else None

		if self.type == self.ENDTIME:
			result = None
			try:
				from NavigationInstance import instance
				if instance and getattr(instance, "RecordTimer", None):
					path = service.getPath()
					for timer in instance.RecordTimer.timer_list:
						if timer.isRunning() and not timer.justplay and timer.record_service:
							filename = getattr(timer, "Filename", None)
							if filename and path == "%s%s" % (filename, timer.record_service.getFilenameExtension()):
								result = timer.end
								break
			except Exception:
				result = None
			if result is None:
				begin = info.getInfo(service, iServiceInformation.sTimeCreate)
				length = info.getLength(service)
				if begin and begin > 0 and length is not None and length >= 0:
					result = begin + length
			return result

		return None

	time = property(getTime)
