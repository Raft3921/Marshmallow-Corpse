on run
	set appPath to POSIX path of (path to me)
	set studioPath to do shell script "/usr/bin/dirname " & quoted form of appPath
	try
		do shell script "/bin/zsh " & quoted form of (studioPath & "/配信スタジオ.command")
	on error messageText
		display alert "配信スタジオを起動できませんでした" message messageText as warning
	end try
end run
