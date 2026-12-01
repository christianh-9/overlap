import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useCheckIns, type CheckIns, type FreeNow as Person } from '../api/checkins'
import { api } from '../api/client'
import { errorMessage, unwrap } from '../api/errors'
import { formatTime, minutesOf } from '../lib/time'
import Avatar from './Avatar'
import { LoadError } from './QueryStatus'

const DURATIONS = [
  { minutes: 30, label: '30 min' },
  { minutes: 60, label: '1 hour' },
  { minutes: 120, label: '2 hours' },
  { minutes: 180, label: '3 hours' },
  { minutes: 240, label: '4 hours' },
]

function timeOf(until: string) {
  return formatTime(minutesOf(new Date(until)))
}

export default function FreeNow() {
  const checkIns = useCheckIns()
  const [notice, setNotice] = useState<string | null>(null)

  return (
    <section aria-labelledby="free-now-heading" className="mb-10">
      <h2 id="free-now-heading" className="font-bold">
        Free now
      </h2>
      <p className="mt-1 text-sm text-moss">Students on campus who checked in as free right now.</p>

      <div className="mt-4">
        {checkIns.isPending ? (
          <p className="text-sm text-moss">Checking who's free...</p>
        ) : checkIns.isError ? (
          <LoadError
            title="Couldn't load who's free"
            error={checkIns.error}
            onRetry={() => checkIns.refetch()}
          />
        ) : (
          <>
            <MyCheckIn mine={checkIns.data.mine} />
            <p role="status" className="mt-3 text-sm empty:mt-0">
              {notice}
            </p>
            {checkIns.data.others.length === 0 ? (
              <p className="mt-4 rounded-card border border-dashed border-moss p-4 text-sm text-moss">
                No one's checked in right now. If you're free, check in so others can find you.
              </p>
            ) : (
              <ul className="mt-4 flex flex-col gap-3">
                {checkIns.data.others.map((person) => (
                  <PersonRow key={person.profile.id} person={person} onNotice={setNotice} />
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </section>
  )
}

function MyCheckIn({ mine }: { mine: CheckIns['mine'] }) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [minutes, setMinutes] = useState(60)
  const [place, setPlace] = useState('')

  const save = useMutation({
    mutationFn: async () =>
      unwrap(await api.PUT('/checkins/me', { body: { minutes, place: place.trim() || null } })),
    onSuccess: (checkIn) => {
      queryClient.setQueryData<CheckIns>(['checkins'], (old) => old && { ...old, mine: checkIn })
      setEditing(false)
    },
  })

  const end = useMutation({
    mutationFn: async () => unwrap(await api.DELETE('/checkins/me')),
    onSuccess: () => {
      queryClient.setQueryData<CheckIns>(['checkins'], (old) => old && { ...old, mine: null })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }

  if (mine && !editing) {
    return (
      <div className="rounded-card border border-ink bg-card p-4">
        <p>
          You're free until{' '}
          <span className="font-mono text-[0.9em] font-medium">{timeOf(mine.until)}</span>
        </p>
        {mine.place && <p className="text-sm text-moss">{mine.place}</p>}
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              setPlace(mine.place ?? '')
              save.reset()
              setEditing(true)
            }}
            className="h-10 rounded-card border border-rule px-4 text-sm font-bold"
          >
            Change
          </button>
          <button
            type="button"
            onClick={() => end.mutate()}
            disabled={end.isPending}
            className="h-10 rounded-card border border-rule px-4 text-sm font-bold disabled:opacity-60"
          >
            {end.isPending ? 'Ending...' : 'End now'}
          </button>
        </div>
        {end.error && (
          <p role="alert" className="mt-2 text-sm text-danger">
            {errorMessage(end.error)}
          </p>
        )}
      </div>
    )
  }

  if (!editing) {
    return (
      <button
        type="button"
        onClick={() => {
          save.reset()
          setEditing(true)
        }}
        className="h-11 rounded-card bg-ink px-5 font-bold text-chalk"
      >
        I'm free now
      </button>
    )
  }

  return (
    <form
      onSubmit={submit}
      className="flex flex-col gap-4 rounded-card border border-rule bg-card p-4"
    >
      <fieldset>
        <legend className="text-sm font-bold">How long are you free?</legend>
        <div className="mt-2 flex flex-wrap gap-2">
          {DURATIONS.map((option) => (
            <label
              key={option.minutes}
              className={`flex h-10 items-center rounded-card border px-4 text-sm font-bold has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-ink ${
                minutes === option.minutes ? 'border-ink bg-ink text-chalk' : 'border-rule'
              }`}
            >
              <input
                type="radio"
                name="minutes"
                value={option.minutes}
                checked={minutes === option.minutes}
                onChange={() => setMinutes(option.minutes)}
                className="sr-only"
              />
              {option.label}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-col gap-2">
        <label htmlFor="checkin-place" className="text-sm font-bold">
          Where? <span className="font-normal text-moss">Optional</span>
        </label>
        <input
          id="checkin-place"
          maxLength={60}
          value={place}
          onChange={(event) => setPlace(event.target.value)}
          placeholder="Library 2nd floor"
          className="h-11 rounded-card border border-rule bg-card px-3"
        />
        <p className="text-sm text-moss">Students at your campus will see this until it ends.</p>
      </div>

      {save.error && (
        <p role="alert" className="text-sm text-danger">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button
          type="button"
          onClick={() => setEditing(false)}
          className="h-10 rounded-card border border-rule px-4 text-sm font-bold"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={save.isPending}
          className="h-10 rounded-card bg-ink px-4 text-sm font-bold text-chalk disabled:opacity-60"
        >
          {save.isPending ? 'Checking in...' : 'Check in'}
        </button>
      </div>
    </form>
  )
}

function PersonRow({ person, onNotice }: { person: Person; onNotice: (notice: string) => void }) {
  const queryClient = useQueryClient()
  const { profile } = person

  const wave = useMutation({
    mutationFn: async () => {
      const path = { params: { path: { user_id: profile.id } } }
      if (person.waved) {
        unwrap(await api.DELETE('/waves/{user_id}', path))
        return { mutual: false }
      }
      return unwrap(await api.POST('/waves/{user_id}', path))
    },
    onSuccess: ({ mutual }) => {
      queryClient.setQueryData<CheckIns>(
        ['checkins'],
        (old) =>
          old && {
            ...old,
            others: old.others.map((p) =>
              p.profile.id === profile.id ? { ...p, waved: !person.waved } : p,
            ),
          },
      )
      queryClient.invalidateQueries({ queryKey: ['matches'], refetchType: 'none' })
      queryClient.invalidateQueries({ queryKey: ['waves'] })
      const name = profile.display_name
      onNotice(
        person.waved
          ? `Wave taken back. ${name} won't see it.`
          : mutual
            ? `You and ${name} both waved. Their contact is on your Connections.`
            : `${name} will see your wave.`,
      )
    },
    onError: (error) => onNotice(errorMessage(error)),
  })

  return (
    <li className="flex items-center justify-between gap-3 rounded-card border border-rule bg-card p-4">
      <div className="flex min-w-0 items-center gap-3">
        <Avatar id={profile.id} name={profile.display_name} photoUrl={profile.photo_url} />
        <div className="min-w-0">
          <p className="truncate font-bold">{profile.display_name}</p>
          <p className="text-sm text-moss">
            Free until{' '}
            <span className="font-mono text-[0.9em] text-ink">{timeOf(person.until)}</span>
          </p>
          {person.place && <p className="truncate text-sm text-moss">{person.place}</p>}
        </div>
      </div>
      <button
        type="button"
        onClick={() => wave.mutate()}
        disabled={wave.isPending}
        aria-label={
          person.waved
            ? `Waved at ${profile.display_name}. Press to take it back.`
            : `Wave at ${profile.display_name}`
        }
        className={`h-10 shrink-0 rounded-card px-4 text-sm font-bold disabled:opacity-60 ${
          person.waved ? 'border border-ink bg-card text-ink' : 'bg-ink text-chalk'
        }`}
      >
        {person.waved ? 'Waved' : 'Wave'}
      </button>
    </li>
  )
}
