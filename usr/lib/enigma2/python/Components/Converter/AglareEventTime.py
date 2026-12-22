from Components.Converter.Converter import Converter
from Components.Converter.Poll import Poll
from time import localtime, strftime, time
from Components.Element import cached, ElementError
from Components.config import config
from enigma import eEPGCache


class AglareEventTime(Poll, Converter):
	STARTTIME = 0
	ENDTIME = 1
	REMAINING = 2
	REMAINING_VFD = 3
	PROGRESS = 4
	DURATION = 5
	ELAPSED = 6
	ELAPSED_VFD = 7
	NEXT_START_TIME = 8
	NEXT_END_TIME = 9
	NEXT_DURATION = 10
	THIRD_START_TIME = 11
	THIRD_END_TIME = 12
	THIRD_DURATION = 13
	TIMES = 14
	NEXT_TIMES = 15
	THIRD_TIMES = 16

	def __init__(self, type):
		Converter.__init__(self, type)
		Poll.__init__(self)
		self.epgcache = eEPGCache.getInstance()
		self.time_format = "%H:%M"
		self.separator = " - "
		parts = [p.strip() for p in str(type or "").split(",") if p.strip()]
		main_type = parts[0] if parts else ""
		for arg in parts[1:]:
			if arg == "WithSeconds":
				self.time_format = "%H:%M:%S"
			elif arg == "Default":
				self.time_format = "%H:%M"
			elif arg.startswith("Format:"):
				self.time_format = arg[7:]

		if main_type == "EndTime":
			self.type = self.ENDTIME
		elif main_type == "Remaining":
			self.type = self.REMAINING
			self.poll_interval = 60 * 1000
			self.poll_enabled = True
		elif main_type == "VFDRemaining":
			self.type = self.REMAINING_VFD
			self.poll_interval = 60 * 1000
			self.poll_enabled = True
		elif main_type == "StartTime":
			self.type = self.STARTTIME
		elif main_type == "Duration":
			self.type = self.DURATION
		elif main_type == "Progress":
			self.type = self.PROGRESS
			self.poll_interval = 30 * 1000
			self.poll_enabled = True
		elif main_type == "Elapsed":
			self.type = self.ELAPSED
			self.poll_interval = 60 * 1000
			self.poll_enabled = True
		elif main_type == "VFDElapsed":
			self.type = self.ELAPSED_VFD
			self.poll_interval = 60 * 1000
			self.poll_enabled = True
		elif main_type == "NextStartTime":
			self.type = self.NEXT_START_TIME
		elif main_type == "NextEndTime":
			self.type = self.NEXT_END_TIME
		elif main_type == "NextDuration":
			self.type = self.NEXT_DURATION
		elif main_type == "ThirdStartTime":
			self.type = self.THIRD_START_TIME
		elif main_type == "ThirdEndTime":
			self.type = self.THIRD_END_TIME
		elif main_type == "ThirdDuration":
			self.type = self.THIRD_DURATION
		elif main_type == "Times":
			self.type = self.TIMES
		elif main_type == "NextTimes":
			self.type = self.NEXT_TIMES
		elif main_type == "ThirdTimes":
			self.type = self.THIRD_TIMES
		else:
			raise ElementError("'%s' is not <StartTime|EndTime|Remaining|Elapsed|Duration|Progress|VFDRemaining|VFDElapsed|NextStartTime|NextEndTime|NextDuration|ThirdStartTime|ThirdEndTime|ThirdDuration|Times|NextTimes|ThirdTimes> for EventTime converter" % type)

	@cached
	def getTime(self):
		assert self.type != self.PROGRESS

		event = self.source.event
		if event is None:
			return None

		st = event.getBeginTime()
		if st is None:
			return None

		if self.type == self.STARTTIME:
			return st

		duration = event.getDuration()
		if duration is None:
			return None

		if self.type == self.DURATION:
			return duration

		et = st + duration
		if self.type == self.ENDTIME:
			return et

		if self.type == self.TIMES:
			return (st, et)

		if self.type in (self.REMAINING, self.REMAINING_VFD, self.ELAPSED, self.ELAPSED_VFD):
			now = int(time())
			remaining = et - now
			if remaining < 0:
				remaining = 0
			start_time = event.getBeginTime()
			end_time = start_time + duration
			elapsed = now - start_time
			if start_time <= now <= end_time:
				osd_swap = getattr(getattr(config.usage, "swap_time_remaining_on_osd", None), "value", "0")
				vfd_swap = getattr(getattr(config.usage, "swap_time_remaining_on_vfd", None), "value", "0")
				is_vfd = self.type in (self.REMAINING_VFD, self.ELAPSED_VFD)
				is_rem = self.type in (self.REMAINING, self.REMAINING_VFD)
				swap_val = vfd_swap if is_vfd else osd_swap
				if swap_val == "1":
					return duration, (elapsed if is_rem else remaining)
				elif swap_val == "2":
					return duration, elapsed, remaining
				elif swap_val == "3":
					return duration, remaining, elapsed
				else:
					return duration, (remaining if is_rem else elapsed)
			else:
				return duration, None

		elif self.type in (self.NEXT_START_TIME, self.NEXT_END_TIME, self.NEXT_DURATION, self.THIRD_START_TIME, self.THIRD_END_TIME, self.THIRD_DURATION, self.NEXT_TIMES, self.THIRD_TIMES):
			reference = self.source.service
			info = reference and self.source.info
			if info is None:
				return
			test = ['IBDCX', (reference.toString(), 1, -1, 1440)]  # search next 24 hours
			self.list = [] if self.epgcache is None else self.epgcache.lookupEvent(test)
			if self.list:
				try:
					if self.type == self.NEXT_START_TIME and self.list[1][1]:
						return self.list[1][1]
					elif self.type == self.NEXT_DURATION and self.list[1][2]:
						return self.list[1][2]
					elif self.type == self.NEXT_END_TIME and self.list[1][1] and self.list[1][2]:
						return int(self.list[1][1]) + int(self.list[1][2])
					elif self.type == self.NEXT_TIMES and self.list[1][1] and self.list[1][2]:
						return (int(self.list[1][1]), int(self.list[1][1]) + int(self.list[1][2]))
					elif self.type == self.THIRD_START_TIME and self.list[2][1]:
						return self.list[2][1]
					elif self.type == self.THIRD_DURATION and self.list[2][2]:
						return self.list[2][2]
					elif self.type == self.THIRD_END_TIME and self.list[2][1] and self.list[2][2]:
						return int(self.list[2][1]) + int(self.list[2][2])
					elif self.type == self.THIRD_TIMES and self.list[2][1] and self.list[2][2]:
						return (int(self.list[2][1]), int(self.list[2][1]) + int(self.list[2][2]))
					else:
						# failed to return any epg data.
						return None
				except BaseException:
					# failed to return any epg data.
					return None

	time = property(getTime)

	@cached
	def getValue(self):
		assert self.type == self.PROGRESS

		event = self.source.event
		if event is None:
			return None

		begin_time = event.getBeginTime()
		duration = event.getDuration()

		if begin_time is None or duration is None:
			return None

		progress = int(time()) - begin_time

		if duration > 0 and progress >= 0:
			if progress > duration:
				progress = duration
			return int(progress * 1000 // duration)
		else:
			return None

	value = property(getValue)
	range = 1000

	@cached
	def getText(self):
		"""Return formatted time string directly (including HH:MM - HH:MM for Times)."""
		if self.type == self.PROGRESS:
			val = self.getValue()
			return "" if val is None else "%d%%" % (val // 10)
		t = self.getTime()
		if t is None:
			return ""
		if self.type in (self.TIMES, self.NEXT_TIMES, self.THIRD_TIMES):
			if isinstance(t, tuple) and len(t) >= 2 and t[0] is not None and t[1] is not None:
				try:
					start_str = strftime(self.time_format, localtime(int(t[0])))
					end_str = strftime(self.time_format, localtime(int(t[1])))
					return "%s%s%s" % (start_str, self.separator, end_str)
				except Exception:
					return ""
			return ""
		if self.type in (self.DURATION, self.NEXT_DURATION, self.THIRD_DURATION):
			return "%d min" % (int(t) // 60)
		if isinstance(t, tuple):
			if self.type in (self.REMAINING, self.REMAINING_VFD, self.ELAPSED, self.ELAPSED_VFD):
				if len(t) >= 2 and t[1] is not None:
					return "+%d min" % (int(t[1]) // 60)
				return "%d min" % (int(t[0]) // 60) if t and t[0] is not None else ""
			return ""
		try:
			return strftime(self.time_format, localtime(int(t)))
		except Exception:
			return ""

	text = property(getText)

	def changed(self, what):
		Converter.changed(self, what)
		if self.type == self.PROGRESS and len(self.downstream_elements):
			if not self.source.event and self.downstream_elements[0].visible:
				self.downstream_elements[0].visible = False
			elif self.source.event and not self.downstream_elements[0].visible:
				self.downstream_elements[0].visible = True
